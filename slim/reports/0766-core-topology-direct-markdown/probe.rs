// Exact production-renderer files; only input DTOs below are test fixtures.
#![allow(dead_code)]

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
        pub tools: Vec<ToolTopology>,
        pub warnings: Vec<Warning>,
        pub edges: Vec<TopologyEdge>,
    }
    pub struct Model { pub provider: String, pub name: String }
    #[derive(Default)]
    pub struct SlotTopology {
        pub id: String, pub order:u32, pub active_module: Option<String>, pub required: bool,
        pub responsibility: String,
    }
    #[derive(Default)]
    pub struct ModuleTopology {
        pub id:String, pub slot:String, pub source:ModuleSourceTopology, pub active: bool,
    }
    #[derive(Default)]
    pub enum ModuleSourceTopology { #[default] Builtin, Process }
    impl ModuleSourceTopology {
        pub fn kind(&self) -> &'static str {
            match self { Self::Builtin=>"builtin", Self::Process=>"process" }
        }
    }
    #[derive(Default)]
    pub struct ToolTopology {
        pub name: String, pub safety: String, pub source: String, pub description: String,
        pub enabled: bool, pub registered: bool,
    }
    pub struct Warning { pub severity: String, pub message: String }
    pub struct TopologyEdge { pub kind:String, pub from:String, pub to:String }
}

mod helpers;
mod map;
mod runtime;
mod markdown {
    include!("markdown.rs");
    pub(super) fn view_span(out:&mut String,value:&str) {
        write!(out,"{}",md_code_span(value)).unwrap();
    }
}

use core::{Model, ModuleSourceTopology, ModuleTopology, SlotTopology, ToolTopology,
    TopologyEdge, TopologySnapshot, Warning};
use std::alloc::{GlobalAlloc,Layout,System};
use std::io::{self,Write};
use std::sync::atomic::{AtomicBool,AtomicUsize,Ordering::Relaxed};

static TRACK:AtomicBool=AtomicBool::new(false);
static CALLS:AtomicUsize=AtomicUsize::new(0);
static BYTES:AtomicUsize=AtomicUsize::new(0);
struct Observed;
#[global_allocator]
static GLOBAL:Observed=Observed;
fn track(bytes:usize) {
    if TRACK.load(Relaxed) {
        CALLS.fetch_add(1,Relaxed);
        BYTES.fetch_add(bytes,Relaxed);
    }
}
unsafe impl GlobalAlloc for Observed {
    unsafe fn alloc(&self,layout:Layout)->*mut u8 {
        track(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self,layout:Layout)->*mut u8 {
        track(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self,p:*mut u8,layout:Layout,size:usize)->*mut u8 {
        track(size);
        unsafe { System.realloc(p,layout,size) }
    }
    unsafe fn dealloc(&self,p:*mut u8,layout:Layout) {
        unsafe { System.dealloc(p,layout) }
    }
}
fn measure<T>(f:impl FnOnce()->T)->(T,usize,usize) {
    CALLS.store(0,Relaxed);
    BYTES.store(0,Relaxed);
    TRACK.store(true,Relaxed);
    let result=f();
    TRACK.store(false,Relaxed);
    (result,CALLS.load(Relaxed),BYTES.load(Relaxed))
}

const TICK:char=char::from_u32(96).unwrap();
fn span(value:&str)->String {
    let mut run=0;
    let mut longest=0;
    for c in value.chars() {
        if c==TICK {
            run+=1;
            longest=longest.max(run);
        } else { run=0; }
    }
    let bytes=value.as_bytes();
    let pad=bytes.first()==Some(&b' ') && bytes.last()==Some(&b' ')
        && bytes.iter().any(|b|*b!=b' ');
    let (fence,interior)=if pad||longest>0 {
        (TICK.to_string().repeat(longest+1),format!(" {value} "))
    } else { (TICK.to_string(),value.to_owned()) };
    format!("{fence}{interior}{fence}")
}
fn frame(out:&mut impl Write,text:&str,capacity:usize) {
    out.write_all(&(text.len() as u64).to_be_bytes()).unwrap();
    out.write_all(&(capacity as u64).to_be_bytes()).unwrap();
    out.write_all(text.as_bytes()).unwrap();
}
fn individual(out:&mut impl Write,stats:&mut impl Write,values:&[String])->usize {
    let mut i=0;
    let mut check=|text:&str| {
        let expected=span(text);
        let mut actual=String::with_capacity(expected.len());
        let (_,calls,bytes)=measure(||markdown::view_span(&mut actual,text));
        assert_eq!(actual,expected,"code span input={text:?}");
        frame(out,&actual,actual.capacity());
        writeln!(stats,"span,{i},{calls},{bytes}").unwrap();
        i+=1;
    };
    for a in values {
        for b in values {
            for c in values { check(&[a.as_str(),b.as_str(),c.as_str()].concat()); }
        }
    }
    for width in [1,2,17,64,129,256,513,1024] {
        check(&format!(" {}🌒אב {} ", TICK.to_string().repeat(width),
                                TICK.to_string().repeat(width/2)));
    }
    i
}
fn cell(value:&str)->String {
    value.trim().replace("\r\n"," ").replace(['\r','\n']," ").replace('|',"\\|")
}
fn prefix(s:&TopologySnapshot)->String {
    let mut label=format!("# Proteus Topology\n\nprofile: {}\ncwd: {}\nmodule_epoch: {tick}{}{tick}\npermission_mode: {}\n",
        span(&s.profile),span(&s.cwd),s.module_epoch,span(&s.permission_mode),tick=TICK);
    if let Some(m)=&s.model {
        label.push_str(&format!("model: {}\n",span(&[m.provider.as_str(),"/",m.name.as_str()].concat())));
    }
    if let Some(p)=&s.config_path {label.push_str(&format!("config_path: {}\n",span(p)));}
    label.push_str(&format!("\nhooks (ordered): {}\n\n## Runtime Path\n\n",span(&s.hooks.join(" -> "))));
    label
}
fn make_case(i:usize,fixtures:&[String])->TopologySnapshot {
    let get=|offset: usize|fixtures[(i*offset+offset)%fixtures.len()].clone();
    let mut s=TopologySnapshot {
        profile:get(1),cwd:format!("/{}/{}",get(3),get(5)),permission_mode:get(9),
        module_epoch:(i%37) as u64,model:(i%3!=0).then(||Model {provider:get(11),name:get(13)}),
        config_path:(i%5!=0).then(||get(17)),hooks:(0..i%5).map(|j|get(j+19)).collect(),
        ..Default::default()
    };
    s.slots=["workflow","context","policy","model","hook","slot | x"].iter().rev().enumerate()
        .take(i%7).map(|(n,id)|SlotTopology{id:(*id).to_owned(),order:((n+i)%3) as u32,
            active_module:((n+i)%3!=0).then(||format!("module{}",n%3)),
            required:(n+i)%2==0,responsibility:get(n+2)}).collect();
    let max=[0,1,2,16,32,33,40,67][i%8];
    let source_ids=["workflow","context","policy","model","hook","slot | x"];
    s.modules=(0..max).map(|j|ModuleTopology {
        id:format!("module{}",j%3),slot:source_ids[(j+i)%source_ids.len()].into(),active:j%2==0,
        source:if (i+j)%2==0 {ModuleSourceTopology::Builtin} else {ModuleSourceTopology::Process},
    }).collect();
    if i%4<=1 {s.modules.sort_by(|a,b|a.slot.cmp(&b.slot));}
    s.tools=(0..i%7).map(|j|ToolTopology {
        name:format!("local-{}",get(j+21)),safety:"read only".into(),source:get(j+1),
        description:get(j+3),enabled:(i+j)%2==0,registered:(i+j)%3==0,
    }).collect();
    s.warnings=(0..i%4).map(|j|Warning {severity:get(j+7),message:get(j+3)}).collect();
    s.edges=(0..i%5).map(|j|TopologyEdge{kind:if j%2==0 {"uses".into()} else {"runtime".into()},
        from:"config".into(),to:format!("slot:{}",source_ids[(j+i)%6])}).collect();
    s
}
fn documents(out:&mut impl Write,stats:&mut impl Write,fixtures:&[String])->usize {
    for i in 0..1536 {
        let snapshot=make_case(i,fixtures);
        let head=prefix(&snapshot);
        let (actual,calls,bytes)=measure(||markdown::render_topology_markdown(&snapshot));
        assert!(actual.starts_with(&head),"heading mismatch {i}: {actual:?}");
        assert!(actual.contains("\n## Diagnostic Map\n\n"));
        assert!(actual.contains("\n## Active Slots\n\n"));
        assert!(actual.contains("\n## Tools\n\n"));
        let warnings=if snapshot.warnings.is_empty() {
            "\n## Warnings\n\n(none)\n".to_owned()
        } else {
            format!("\n## Warnings\n\n{}",snapshot.warnings.iter().map(|row|
                format!("- {} {}\n",span(&row.severity),cell(&row.message))).collect::<String>())
        };
        assert!(actual.ends_with(&warnings),"warning mismatch {i}: {actual:?}");
        assert_eq!(actual.capacity(),actual.len());
        frame(out,&actual,actual.capacity());
        writeln!(stats,"doc,{i},{calls},{bytes}").unwrap();
    }
    1536
}
fn main() {
    let templates=[""," ","  "," a ","中","\r\n","\0","\t","🔍", "|", "a|\r\nb",
                    " C:\\p ", "𐍈","a\u{0301}", "éb", " x  ",":","(&)"];
    let mut values=templates.into_iter().map(str::to_owned).collect::<Vec<_>>();
    values.extend([TICK.to_string(),TICK.to_string().repeat(2),
        format!(" {TICK}x{TICK} "),format!("{} a {}",TICK.to_string().repeat(3),TICK)]);
    let mut stats=io::BufWriter::new(io::stderr().lock());
    let mut out=io::BufWriter::new(io::stdout().lock());
    let spans=individual(&mut out,&mut stats,&values);
    let docs=documents(&mut out,&mut stats,&values);
    out.flush().unwrap();
    writeln!(stats,"total,{spans},{docs}").unwrap();
    stats.flush().unwrap();
}
