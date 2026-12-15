// The formatter and CLI/topology source are the exact Git blobs.
// Only the in-memory topology DTO fixtures are local test types.
#![allow(dead_code)]

mod diagnostic_table;
mod helpers;
mod table;
include!("render_cli.rs");

mod core {
    #[derive(Default)]
    pub struct TopologySnapshot {
        pub profile: String,
        pub cwd: String,
        pub permission_mode: String,
        pub module_epoch: u64,
        pub model: Option<Model>,
        pub config_path: Option<String>,
        pub hooks: Vec<String>,
        pub slots: Vec<SlotTopology>,
        pub modules: Vec<ModuleTopology>,
        pub tools: Vec<Tool>,
        pub warnings: Vec<Warning>,
    }
    pub struct Model { pub provider: String, pub name: String }
    pub struct SlotTopology { pub id: String, pub order: u32, pub active_module: Option<String> }
    pub struct ModuleTopology { pub id: String, pub slot: String, pub source: Source }
    pub struct Source(pub &'static str);
    impl Source {
        pub fn kind(&self) -> &'static str { self.0 }
    }
    pub struct Tool {
        pub name: String, pub safety: String, pub source: String,
        pub enabled: bool, pub registered: bool,
    }
    pub struct Warning { pub severity: String, pub message: String }
}

use std::alloc::{GlobalAlloc,Layout,System};
use std::cell::RefCell;
use std::io::{self, Write};
use std::sync::atomic::{AtomicBool,AtomicUsize,Ordering::Relaxed};
use core::*;

static TRACK: AtomicBool=AtomicBool::new(false);
static CALLS: AtomicUsize=AtomicUsize::new(0);
static BYTES: AtomicUsize=AtomicUsize::new(0);
struct Observe;
#[global_allocator]
static CHOSEN: Observe=Observe;
fn allocation(size: usize) {
    if TRACK.load(Relaxed) {
        CALLS.fetch_add(1,Relaxed);
        BYTES.fetch_add(size,Relaxed);
    }
}
unsafe impl GlobalAlloc for Observe {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        allocation(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self,layout: Layout) -> *mut u8 {
        allocation(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize)->*mut u8 {
        allocation(size);
        unsafe { System.realloc(p,layout,size) }
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p,layout) }
    }
}
fn measure<T>(f: impl FnOnce()->T) -> (T, usize,usize) {
    CALLS.store(0,Relaxed);
    BYTES.store(0,Relaxed);
    TRACK.store(true,Relaxed);
    let value=f();
    TRACK.store(false,Relaxed);
    (value,CALLS.load(Relaxed),BYTES.load(Relaxed))
}
fn record(out:&mut impl Write, data:&str,n:usize,alloc:usize,bytes:usize) {
    for value in [data.len(),n,alloc,bytes] {
        out.write_all(&(value as u64).to_be_bytes()).unwrap();
    }
    out.write_all(data.as_bytes()).unwrap();
}

fn oracle<const N: usize>(initial:&str,head:[&str;N],rows:&[[&str;N]]) -> String {
    let widths=std::array::from_fn::<_,N,_>(|i| {
        rows.iter().map(|row|row[i].chars().count()).chain([head[i].chars().count()]).max().unwrap()
    });
    let row=|cells:[&str;N]| {
        cells.into_iter().zip(widths).map(|(cell,width)| {
            let spaces=width - cell.chars().count();
            [cell, &" ".repeat(spaces)].concat()
        }).collect::<Vec<_>>().join("  ")
    };
    let mut lines=vec![row(head), widths.into_iter().map(|w|"-".repeat(w)).collect::<Vec<_>>().join("  ")];
    for cells in rows { lines.push(row(*cells)); }
    [initial,&lines.join("\n")].concat()
}

fn matrices<const N:usize>(output: &mut impl Write) -> usize {
    const TOKENS:[&str;15]=["","a","  ","🔍","е","𐍈","A\u{0301}","候補","x\t","","a\nb",
                           "\0","−7","  spaced  ","abc\r\nxyz"];
    let generate=|i:&mut u64| {
        *i=i.wrapping_mul(2862933555777941757).wrapping_add(3037000493);
        TOKENS[(*i>>24) as usize % TOKENS.len()]
    };
    let mut seed=864337+N as u64;
    let mut total=0;
    for count in [0,1,2,3,7,17,29,54] {
        for i in 0..24 {
            let head: [&str;N]=std::array::from_fn(|_|generate(&mut seed));
            let rows=(0..count).map(|_|std::array::from_fn(|_|generate(&mut seed))).collect::<Vec<_>>();
            for (initial,spare) in [("",0),("",9),("",900),("prefix\n",0),("α:\0",32)] {
                let mut value=String::with_capacity(spare);
                value.push_str(initial);
                let (_,calls,bytes)=measure(||diagnostic_table::write_table(
                    &mut value,head,rows.iter().copied()));
                let expected=oracle(initial,head,&rows);
                assert_eq!(value,expected, "columns={N} rows={count} seed case={i}");
                if initial.is_empty() && spare==0 {
                    assert_eq!(value.capacity(),value.len());
                    assert_eq!((calls,bytes),(1,value.len()));
                }
                record(output,&value,value.capacity(),calls,bytes);
                total+=1;
            }
            let (value,calls,bytes)=measure(||render_table(head,&rows));
            assert_eq!(value,oracle("",head,&rows));
            record(output,&value,value.capacity(),calls,bytes);
            total+=1;
        }
    }
    total
}

struct Audit<'a,const N:usize> {
    rows: &'a [[&'a str;N]], events:&'a RefCell<Vec<(u8,usize)>>, idx:usize, lane:u8,
}
impl<const N:usize> Clone for Audit<'_,N> {
    fn clone(&self)->Self {
        self.events.borrow_mut().push((10,self.idx));
        Self { rows:self.rows, events:self.events, idx:self.idx, lane:1 }
    }
}
impl<'a,const N:usize> Iterator for Audit<'a,N> {
    type Item=[&'a str;N];
    fn next(&mut self)->Option<Self::Item> {
        let idx=self.idx;
        self.events.borrow_mut().push((self.lane,idx));
        self.idx+=1;
        self.rows.get(idx).copied()
    }
    fn size_hint(&self)->(usize,Option<usize>) {
        let n=self.rows.len().saturating_sub(self.idx);
        (n,Some(n))
    }
}
impl<const N:usize> ExactSizeIterator for Audit<'_,N> {
    fn len(&self)->usize {
        self.events.borrow_mut().push((8,self.idx));
        self.rows.len().saturating_sub(self.idx)
    }
}
fn audit(out:&mut impl Write)->usize {
    for n in 0..17 {
        let data=(0..n).map(|i|if i%2==0 {["α","two"]} else {["x"," "]})
            .collect::<Vec<_>>();
        for prefix in ["","before "] {
            let events=RefCell::new(Vec::new());
            let source=Audit {rows:&data, events:&events, idx:0, lane:0};
            let mut text=prefix.to_owned();
            diagnostic_table::write_table(&mut text,["h","j"],source);
            assert_eq!(text,oracle(prefix,["h","j"],&data));
            let expected=[vec![(10,0)], (0..=n).map(|i|(1,i)).collect(),
                          if prefix.is_empty() {vec![(8,0)]} else {vec![]},
                          (0..=n).map(|i|(0,i)).collect()].concat();
            assert_eq!(*events.borrow(),expected);
            let log=format!("{:?}",events.borrow());
            record(out,&text,text.capacity(),0,0);
            record(out,&log,0,0,0);
        }
    }
    34
}
fn topology(out:&mut impl Write)->usize {
    let mut probes=0;
    for models in [0,1,31,32,33,70] {
        for n in [0,1,2,5] {
            for sorted in [false,true] {
                for theme in 0..4 {
                    let mut snap=TopologySnapshot {
                        profile:"пример".to_string(),cwd:"$HOME/路径".to_string(),module_epoch:17,
                        model: (theme%2==0).then(|| Model{provider:"fixture".into(),name:"model".into()}),
                        hooks: if n>0 {vec!["∑".into(),"hook 边".into()]} else {vec![]},
                        ..Default::default()
                    };
                    snap.slots=(0..n).rev().map(|i|SlotTopology{id:format!("slot{i}"),order:(i%3) as u32,
                        active_module: if (i+theme)%3!=0 {Some(format!("active{}",i%2))} else {None}}).collect();
                    snap.modules=(0..models).map(|i|ModuleTopology {
                        id:format!("active{}",i%2),slot:format!("slot{}",i%5),
                        source:Source(if i%4<2 {"native"} else {"process"}),
                    }).collect();
                    if sorted { snap.modules.sort_by(|a,b|a.slot.cmp(&b.slot)); }
                    snap.tools=(0..n).map(|i| Tool{name:format!("local 🌿 {i}"),
                        safety:"readonly".into(),source:format!("来源 {i}"),
                        enabled:i%2==0,registered:i%3!=0}).collect();
                    if theme>1 { snap.warnings.push(Warning{severity:"warn".into(),message:"a multiline\n notice".into()});}
                    let (actual,alloc,bytes)=measure(||table::render_topology_table(&snap));
                    let mut expect=format!("Proteus topology\nprofile: {}\ncwd: {}\nmodule epoch: {}\n",
                        snap.profile,snap.cwd,snap.module_epoch);
                    if let Some(model)=&snap.model {
                        expect.push_str(&format!("model: {}/{}\n",model.provider,model.name));
                    }
                    expect.push_str(&format!("\nHooks (ordered): {}\nActive slots:\n",snap.hooks.join(" -> ")));
                    let mut ordered=snap.slots.iter().collect::<Vec<_>>();
                    ordered.sort_by_key(|slot|slot.order);
                    let rows=ordered.iter().filter_map(|slot| {
                        let active=slot.active_module.as_deref()?;
                        let src=snap.modules.iter().find(|m|m.slot==slot.id && m.id==active)
                            .map_or("-",|m|m.source.kind());
                        Some([slot.id.as_str(),active,src])
                    }).collect::<Vec<_>>();
                    expect=oracle(&expect,["slot","active_module","source"],&rows);
                    expect.push_str("\n\nTools:\n");
                    let rows=snap.tools.iter().map(|tool|[tool.name.as_str(),tool.safety.as_str(),
                        tool.source.as_str(),if tool.enabled {"yes"} else {"no"},
                        if tool.registered {"yes"} else {"no"}]).collect::<Vec<_>>();
                    expect=oracle(&expect,["tool","safety","source","enabled","registered"],&rows);
                    if !snap.warnings.is_empty() {
                        expect.push_str("\n\nWarnings:");
                        for w in &snap.warnings {
                            expect.push_str(&format!("\n- {}: {}",w.severity,w.message));
                        }
                    }
                    assert_eq!(actual,expect);
                    record(out,&actual,actual.capacity(),alloc,bytes);
                    probes+=1;
                }
            }
        }
    }
    probes
}
fn main() {
    let mut out=io::BufWriter::new(io::stdout().lock());
    let sizes=[matrices::<0>(&mut out),matrices::<1>(&mut out),matrices::<2>(&mut out),
        matrices::<3>(&mut out),matrices::<4>(&mut out),matrices::<5>(&mut out),
        matrices::<8>(&mut out),matrices::<17>(&mut out)];
    let audit=audit(&mut out);
    let topology=topology(&mut out);
    let huge="é😀\u{0301}".repeat(2048);
    let lines=[[huge.as_str(),"header"],["ok",""]];
    let (value,n,bytes)=measure(||render_table(["A","📚"],&lines));
    assert_eq!(value,oracle("",["A","📚"],&lines));
    record(&mut out,&value,value.capacity(),n,bytes);
    out.flush().unwrap();
    eprintln!("{} table/CLI fixtures, {audit} iterator order traces, {topology} actual topology renders, 1 long UTF-8",
        sizes.iter().sum::<usize>());
}
