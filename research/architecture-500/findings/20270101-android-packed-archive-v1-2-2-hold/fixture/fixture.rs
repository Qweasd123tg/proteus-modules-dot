#![allow(dead_code)]
// Host physical ownership phase only; exact wire, no product integration.
#[path = "wire.rs"] mod wire;
#[path = "old_phase.rs"] mod old;
use std::{alloc::System, collections::VecDeque, hint::black_box, mem::size_of, ops::Range, time::Instant};
use wire::{Message, ChildLink, HistoryCursor, Role, ToolLayout, TurnInfo};
use uuid::Uuid;
use old::OldArchive;
#[global_allocator] static ALLOC: System = System;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct Metrics {
    rows: usize, owner_inline: usize,
    row_slots: usize, row_bytes: usize,
    block_slots: usize, block_bytes: usize,
    column_slots: usize, column_bytes: usize,
    leaf_bytes: usize, backing_owners: usize, leaf_owners: usize,
}
impl Metrics {
    fn string(&mut self, s: &String) {
        self.leaf_bytes += s.capacity();
        self.leaf_owners += usize::from(s.capacity() != 0);
    }
    fn leaves(&mut self, id:&String, text:&String, child:Option<&ChildLink>,
        name:Option<&String>, status:Option<&String>, layout:Option<&ToolLayout>, turn:Option<&TurnInfo>) {
        self.string(id); self.string(text);
        for s in [name, status, child.map(|x| &x.title), layout.and_then(|x| x.chain.as_ref()),
            layout.and_then(|x| x.parent.as_ref()), turn.map(|x| &x.model)].into_iter().flatten() {
            self.string(s);
        }
    }
    fn column<T>(&mut self, v:&Vec<T>) {
        self.column_slots += v.capacity();
        self.column_bytes += v.capacity()*size_of::<T>();
        self.backing_owners += usize::from(v.capacity()!=0);
    }
    fn policy(self)->usize { self.rows*size_of::<Message>()+self.leaf_bytes }
    fn requested(self)->usize { self.row_bytes+self.block_bytes+self.column_bytes+self.leaf_bytes }
    fn emit(self, shape:&str, n:usize, variant:&str, direction:&str, stage:&str) {
        println!("METRIC,{shape},{n},{variant},{direction},{stage},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            self.rows,self.owner_inline,self.row_slots,self.row_bytes,self.block_slots,self.block_bytes,
            self.column_slots,self.column_bytes,self.leaf_bytes,self.backing_owners,self.leaf_owners,
            self.policy(),self.requested());
    }
}

mod packed {
    // Product hypothesis unchanged; only fixture-only metrics appended.
    include!("packed_archive.rs");
    use super::Metrics;
    impl CompactArchive {
        pub(super) fn metrics(&self)->Metrics {
            let mut m=Metrics { rows:self.len(), owner_inline:std::mem::size_of::<Self>(),
                block_slots:self.blocks.capacity(), block_bytes:self.blocks.capacity()*std::mem::size_of::<Block>(),
                backing_owners:usize::from(self.blocks.capacity()!=0), ..Metrics::default() };
            for b in &self.blocks {
                m.row_slots += b.rows.capacity();
                m.row_bytes += b.rows.capacity()*std::mem::size_of::<Core>();
                m.backing_owners += usize::from(b.rows.capacity()!=0);
                let c=&b.columns;
                m.column(&c.prefixes);m.column(&c.children);m.column(&c.tool_names);
                m.column(&c.tool_statuses);m.column(&c.layouts);m.column(&c.spans);m.column(&c.turns);
                for r in b.rows.iter() {
                    let view=ArchivedRow{core:r,columns:c};
                    m.leaves(view.id(),view.text(),view.child(),view.tool_name(),view.tool_status(),view.tool_layout(),view.turn());
                }
            }
            m
        }
    }
    pub(super) fn layout()->(usize,usize,usize) {
        (std::mem::size_of::<Core>(),std::mem::size_of::<Block>(),std::mem::size_of::<CompactArchive>())
    }
}
use packed::{CompactArchive, ArchivedRow};

fn strip_watch(rows:&mut [Message]) {
    for row in rows { if let Some(layout)=&mut row.tool_layout {layout.watch=None;} }
}
fn base(i:usize)->Message {
    Message {
        id:format!("saved-{i}"),role:match i%3 {0=>Role::User,1=>Role::Assistant,_=>Role::System},
        text:format!("row {i} — hello"),
        streaming:false,outside_context:i%11==0,prefix:None,child:None,
        timestamp_ms:Some(i as i64),tool_name:None,tool_status:None,
        tool_layout:None,tool_span:None,turn:None,
    }
}
fn turn(i:usize)->TurnInfo {
    TurnInfo{input_tokens:Some(i as u64),cached_input_tokens:Some(2),output_tokens:Some(3),
        tps:Some(if i%2==0{-0.}else{0.}),model:"model".into()}
}
fn tool(m:&mut Message,i:usize) {
    m.role=Role::Tool;m.text="exec_command · completed".into();
    m.tool_name=Some("exec_command".into());m.tool_status=Some("completed".into());
    m.tool_span=Some(i..i+1);
    m.tool_layout=Some(ToolLayout{watch:None,chain:Some(format!("saved-{}",i/10*10)),parent:None,
        calls:None,patch:Some((2,1)),lines:Some(3)});
}
fn fragment(m:&mut Message,i:usize) {
    m.role=Role::Assistant;m.text="界".repeat(32*1024); // exactly 96 KiB UTF-8
    m.prefix=Some(HistoryCursor{watch:Uuid::from_u128(1),epoch:Uuid::from_u128(2),before:i+1,text_end:Some(17)});
}
fn message(shape:&str,i:usize,n:usize)->Message {
    let mut m=base(i);
    match shape {
        "plain"=>{},
        "tool"=>tool(&mut m,i),
        "mixed"=>match i%6 {
            0=>{},1=>{m.role=Role::Assistant;m.turn=Some(turn(i));},
            2=>tool(&mut m,i),
            3=>{m.role=Role::Reasoning;m.tool_span=Some(i..i+1);
                m.tool_layout=Some(ToolLayout{chain:Some(format!("saved-{}",i/10*10)),..ToolLayout::default()});},
            4=>{m.role=Role::Tool;m.text="child · completed".into();m.tool_status=Some("completed".into());
                m.child=Some(ChildLink{watch:Uuid::from_u128(3),id:Uuid::from_u128(i as u128+4),title:"child".into()});
                m.tool_span=Some(i..i+1);},
            _=>{m.role=Role::System;m.turn=Some(turn(i));},
        },
        // Receiver-only fully populated row. Not an actual Desktop producer
        // distribution. Old/new owner admission still clears layout.watch.
        "full"=>{
            tool(&mut m,i);m.prefix=Some(HistoryCursor{watch:Uuid::from_u128(1),epoch:Uuid::from_u128(2),
                before:i+1,text_end:Some(17)});
            m.child=Some(ChildLink{watch:Uuid::from_u128(3),id:Uuid::from_u128(i as u128+4),title:"child".into()});
            m.tool_layout.as_mut().unwrap().parent=Some("parent".into());
            m.tool_layout.as_mut().unwrap().watch=Some(Uuid::from_u128(5));
            m.turn=Some(turn(i));
        },
        "unicode"=>{if i==n/2 {fragment(&mut m,i)}else{m.text="фраза q".into()}},
        _=>panic!("shape"),
    }
    m
}
const PAGE_ROWS:usize=100;
const PAGE_TEXT:usize=96*1024;
fn pages_from(shape:&str,first:usize,n:usize)->Vec<Vec<Message>> {
    // Exact producer bounds on row/text count, not a claim of actual row
    // frequency, actual cursor transactions, or real captured desktop data.
    let mut all=Vec::new(); let mut page=Vec::new();let mut bytes=0;
    for i in first..first+n {
        let m=message(shape,i,first+n);
        assert!(m.text.len()<=PAGE_TEXT);
        if !page.is_empty() && (page.len()==PAGE_ROWS || bytes+m.text.len()>PAGE_TEXT) {
            all.push(std::mem::take(&mut page));bytes=0;
        }
        bytes+=m.text.len();page.push(m);
    }
    if !page.is_empty(){all.push(page);}
    assert!(all.iter().all(|p|p.len()<=PAGE_ROWS&&p.iter().map(|m|m.text.len()).sum::<usize>()<=PAGE_TEXT));
    all
}
fn pages(shape:&str,n:usize)->Vec<Vec<Message>> { pages_from(shape,0,n) }

fn role(r:&Role)->u64 {
    match r {Role::User=>1,Role::Assistant=>2,Role::Reasoning=>3,Role::Tool=>4,Role::System=>5}
}
fn common(id:&String,text:&String,r:&Role,stream:bool,outside:bool,time:Option<i64>)->u64 {
    (id.len() as u64).wrapping_add(text.len() as u64).wrapping_add(role(r))
        .wrapping_add(stream as u64).wrapping_add((outside as u64)*2)
        .wrapping_add(time.unwrap_or(0) as u64)
        .wrapping_add(text.as_bytes().first().copied().unwrap_or(0) as u64)
}
fn extras(prefix:Option<&HistoryCursor>,child:Option<&ChildLink>,name:Option<&String>,
    status:Option<&String>,layout:Option<&ToolLayout>,span:Option<&Range<usize>>,turn:Option<&TurnInfo>)->u64 {
    let mut x=0u64;
    if let Some(p)=prefix {x=x.wrapping_add(1+p.before as u64+p.text_end.unwrap_or(0) as u64);}
    if let Some(c)=child {x=x.wrapping_add(3+c.title.len() as u64);}
    if let Some(s)=name {x=x.wrapping_add(5+s.len() as u64);}
    if let Some(s)=status {x=x.wrapping_add(7+s.len() as u64);}
    if let Some(l)=layout {
        x=x.wrapping_add(11+l.chain.as_ref().map_or(0,String::len) as u64
            +l.parent.as_ref().map_or(0,String::len) as u64+l.calls.unwrap_or(0)
            +l.lines.unwrap_or(0) as u64+l.patch.map_or(0,|(a,b)|a+b) as u64
            +u64::from(l.watch.is_some()));
    }
    if let Some(s)=span {x=x.wrapping_add(13+s.start as u64+s.end as u64);}
    if let Some(t)=turn {x=x.wrapping_add(17+t.model.len() as u64+t.input_tokens.unwrap_or(0)
        +t.cached_input_tokens.unwrap_or(0)+t.output_tokens.unwrap_or(0))
        .wrapping_add(t.tps.map(f64::to_bits).unwrap_or(0));}
    x
}
fn old_common(r:&Message)->u64 {common(&r.id,&r.text,&r.role,r.streaming,r.outside_context,r.timestamp_ms)}
fn new_common(r:ArchivedRow<'_>)->u64 {common(r.id(),r.text(),r.role(),r.streaming(),r.outside_context(),r.timestamp_ms())}
fn old_full(r:&Message)->u64 {old_common(r).wrapping_add(extras(r.prefix.as_ref(),r.child.as_ref(),
    r.tool_name.as_ref(),r.tool_status.as_ref(),r.tool_layout.as_ref(),r.tool_span.as_ref(),r.turn.as_ref()))}
fn new_full(r:ArchivedRow<'_>)->u64 {new_common(r).wrapping_add(extras(r.prefix(),r.child(),r.tool_name(),
    r.tool_status(),r.tool_layout(),r.tool_span(),r.turn()))}

trait Owner:Default {
    fn append_page(&mut self,p:Vec<Message>);
    fn prepend_page(&mut self,p:Vec<Message>);
    fn truncate_owner(&mut self,n:usize);
    fn clear_owner(&mut self);
    fn len_owner(&self)->usize;
    fn metrics(&self)->Metrics;
    fn scan_common(&self)->u64;
    fn scan_full(&self,r:Range<usize>)->u64;
}
impl Owner for OldArchive {
    fn append_page(&mut self,p:Vec<Message>){self.append(p)}
    fn prepend_page(&mut self,p:Vec<Message>){self.prepend(p)}
    fn truncate_owner(&mut self,n:usize){self.truncate(n)}
    fn clear_owner(&mut self){self.clear()}
    fn len_owner(&self)->usize{self.rows.len()}
    fn metrics(&self)->Metrics{
        let mut m=Metrics{rows:self.rows.len(),owner_inline:size_of::<Self>(),
            row_slots:self.rows.capacity(),row_bytes:self.rows.capacity()*size_of::<Message>(),
            backing_owners:usize::from(self.rows.capacity()!=0),..Metrics::default()};
        for r in &self.rows {
            m.leaves(&r.id,&r.text,r.child.as_ref(),r.tool_name.as_ref(),r.tool_status.as_ref(),
                r.tool_layout.as_ref(),r.turn.as_ref());
        }
        assert_eq!(m.leaf_bytes,self.rows.iter().map(Message::heap_bytes).sum::<usize>());
        m
    }
    #[inline(never)]
    fn scan_common(&self)->u64 {
        self.rows.iter().map(old_common).fold(0,u64::wrapping_add)
    }
    #[inline(never)]
    fn scan_full(&self,r:Range<usize>)->u64 {
        self.rows.range(r).map(old_full).fold(0,u64::wrapping_add)
    }
}
impl Owner for CompactArchive {
    fn append_page(&mut self,mut p:Vec<Message>){strip_watch(&mut p);self.append(p)}
    fn prepend_page(&mut self,mut p:Vec<Message>){strip_watch(&mut p);self.prepend(p)}
    fn truncate_owner(&mut self,n:usize){self.truncate(n)}
    fn clear_owner(&mut self){self.clear()}
    fn len_owner(&self)->usize{self.len()}
    fn metrics(&self)->Metrics{CompactArchive::metrics(self)}
    #[inline(never)]
    fn scan_common(&self)->u64 {
        self.iter().map(new_common).fold(0,u64::wrapping_add)
    }
    #[inline(never)]
    fn scan_full(&self,r:Range<usize>)->u64 {
        self.range(r).map(new_full).fold(0,u64::wrapping_add)
    }
}
#[inline(never)]
fn build<A:Owner>(pages:Vec<Vec<Message>>,prepend:bool)->A {
    let mut a=A::default();
    if prepend {for p in pages.into_iter().rev(){a.prepend_page(p);}}
    else {for p in pages {a.append_page(p);}}
    a
}
fn keep(n:usize)->usize{if n<=1 {0}else{(n/8+3).min(n-1)}}
fn check(a:&OldArchive,b:&CompactArchive,n:usize) {
    assert_eq!(a.len_owner(),n);assert_eq!(b.len_owner(),n);
    assert!(a.rows.iter().zip(b.iter()).all(|(w,r)|r.same_wire(w)));
    assert!(a.rows.iter().rev().zip(b.iter().rev()).all(|(w,r)|r.same_wire(w)));
    for (i,w) in a.rows.iter().enumerate(){assert!(b.get(i).unwrap().same_wire(w));}
    assert!(b.get(n).is_none());
    assert_eq!(a.scan_common(),b.scan_common());assert_eq!(a.scan_full(0..n),b.scan_full(0..n));
    let am=a.metrics();let bm=b.metrics();
    assert_eq!(am.leaf_bytes,bm.leaf_bytes);assert_eq!(am.leaf_owners,bm.leaf_owners);assert_eq!(am.policy(),bm.policy());
    for begin in (0..=n).step_by(97) {
        let end=(begin+173).min(n);
        assert_eq!(a.scan_full(begin..end),b.scan_full(begin..end));
        let mut x=a.rows.range(begin..end);let mut y=b.range(begin..end);
        while x.len()!=0{
            assert_eq!(x.len(),y.len());
            let (m,r)=if x.len()%2==0 {(x.next().unwrap(),y.next().unwrap())}
                else {(x.next_back().unwrap(),y.next_back().unwrap())};
            assert!(r.same_wire(m));
        }
        assert!(y.next().is_none()&&y.next_back().is_none());
    }
}
const SHAPES:[(&str,usize);14]=[
    ("plain",0),("plain",1),("plain",100),("plain",5000),("plain",50000),
    ("tool",15),("tool",16),("tool",99),("tool",100),("tool",5000),("tool",50000),("mixed",5000),("full",5000),("unicode",100),
];
fn parity(){
    let (core,block,packed)=packed::layout();
    println!("LAYOUT,{},{},{},{core},{block},{packed}",size_of::<Message>(),size_of::<OldArchive>(),size_of::<HistoryCursor>());
    for (shape,n) in SHAPES {
        for prepend in [false,true] {
            let mut a=build::<OldArchive>(pages(shape,n),prepend);
            let mut b=build::<CompactArchive>(pages(shape,n),prepend);
            check(&a,&b,n);
            let hash=a.scan_full(0..n);
            let leaf=a.metrics().leaf_bytes;
            let k=keep(n);a.truncate_owner(k);b.truncate_owner(k);check(&a,&b,k);
            a.clear_owner();b.clear_owner();check(&a,&b,0);
            println!("PARITY,{shape},{n},{},{hash},{leaf}",if prepend{"prepend"}else{"append"});
        }
    }
    // Real one-page physical prepend threshold (old branch count>=16 AND
    // count<=existing owner). Existing100 archived rows, fresh disjoint
    // page15/16/99/100, no live-slide or whole Thread claim.
    for n in [15usize,16,99,100] {
        let mut a=build::<OldArchive>(pages_from("tool",n,100),true);
        let mut b=build::<CompactArchive>(pages_from("tool",n,100),true);
        // Fresh constructor for each lane; String::clone can shrink capacity.
        let page=|| (0..n).map(|i|message("tool",i,n+100)).collect::<Vec<_>>();
        a.prepend_page(page());b.prepend_page(page());
        check(&a,&b,n+100);
        assert_eq!(a.rows.front().unwrap().id,"saved-0");
        assert_eq!(a.rows.back().unwrap().id,format!("saved-{}",n+99));
        println!("PAGE_PARITY,tool,{n},{},{}",a.scan_full(0..n+100),a.metrics().leaf_bytes);
    }
    // Mixed ends in the same block and partial rewind: retained columns need
    // remap by original slot, not row order. Source prototype tests remain
    // separately registered; this exercises the compiled owner in this ELF.
    let mut a=OldArchive::default();let mut b=CompactArchive::default();
    for (n,first,front) in [(37,900,false),(98,800,true),(174,1000,false),(1,700,true),(333,300,true)] {
        let page=|| (first..first+n).map(|i|message("full",i,first+n)).collect::<Vec<_>>();
        if front{a.prepend_page(page());b.prepend_page(page());}
        else{a.append_page(page());b.append_page(page());}
        check(&a,&b,a.len_owner());
    }
    for k in [401,201,100,99,35,1,0]{
        a.truncate_owner(k);b.truncate_owner(k);check(&a,&b,k);
    }
    println!("MUTATION,both-ends,rewind,clear,exact");
}
fn memory<A:Owner>(shape:&str,n:usize,variant:&str,prepend:bool){
    let mut a=build::<A>(pages(shape,n),prepend);
    let direction=if prepend{"prepend"}else{"append"};
    a.metrics().emit(shape,n,variant,direction,"active");
    a.truncate_owner(keep(n));a.metrics().emit(shape,n,variant,direction,"rewind");
    a.clear_owner();a.metrics().emit(shape,n,variant,direction,"clear");
}
fn cpu_ns()->u64{
    std::fs::read_to_string("/proc/thread-self/schedstat").unwrap()
        .split_whitespace().next().unwrap().parse().unwrap()
}
fn timed<T>(f:impl FnOnce()->T)->(T,u64,u128){
    let c=cpu_ns();let t=Instant::now();
    let x=f();let wall=t.elapsed().as_nanos();let cpu=cpu_ns().checked_sub(c).unwrap();
    (x,cpu,wall)
}
fn bench<A:Owner>(shape:&str,n:usize,op:&str,rounds:usize)->(u64,u128,u64,usize){
    assert!(rounds!=0);
    match op {
        "append"|"prepend"=>{
            // Retain all outputs until clock stops. No output-owner drop, generator or
            // owned-input clone inside the timed mutation phase; consumed input containers retire inside. Bound inputs.
            assert!(n.saturating_mul(rounds)<=200_000);
            let pending:Vec<_>=(0..rounds).map(|_|pages(shape,n)).collect();
            let mut owners=Vec::with_capacity(rounds);
            let (_,cpu,wall)=timed(||for p in pending {owners.push(black_box(build::<A>(p,op=="prepend")));});
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==n));black_box(&owners);
            (cpu,wall,black_box(sum),rounds)
        }
        "prepend-page"=>{
            assert!(n<=100&&(n+100).saturating_mul(rounds)<=200_000);
            let mut owners:Vec<_>=(0..rounds).map(|_|build::<A>(pages_from(shape,n,100),true)).collect();
            let incoming:Vec<Vec<_>>=(0..rounds).map(|_|(0..n).map(|i|message(shape,i,n+100)).collect()).collect();
            let (_,cpu,wall)=timed(||for(a,p)in owners.iter_mut().zip(incoming){black_box(a).prepend_page(p);});
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==n+100));black_box(&owners);
            (cpu,wall,black_box(sum),rounds)
        }
        "rewind"=>{
            assert!(n.saturating_mul(rounds)<=200_000);
            let mut owners:Vec<_>=(0..rounds).map(|_|build::<A>(pages(shape,n),true)).collect();
            let k=keep(n);
            let (_,cpu,wall)=timed(||for a in &mut owners {black_box(a).truncate_owner(k);});
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==k));black_box(&owners);
            (cpu,wall,black_box(sum),rounds)
        }
        "iterate"|"range"=>{
            assert!(n!=0);
            let a=build::<A>(pages(shape,n),true);
            let width=64.min(n);
            let probes:Vec<_>=(0..rounds).map(|i| {
                let start=(i.wrapping_mul(104729))%(n-width+1);start..start+width
            }).collect();
            black_box(a.scan_common());black_box(a.scan_full(0..n));
            let (hash,cpu,wall)=timed(||{
                if op=="iterate" {
                    (0..rounds).map(|_|black_box(&a).scan_common()).fold(0,u64::wrapping_add)
                }else{
                    probes.iter().map(|r|black_box(&a).scan_full(black_box(r.clone()))).fold(0,u64::wrapping_add)
                }
            });
            let calls=if op=="iterate"{n*rounds}else{width*rounds};
            (cpu,wall,black_box(hash),calls)
        }
        _=>panic!("operation"),
    }
}
// Both labels call this literal same live-only wire lane. It is a noise
// control and demonstrates scope, NOT proof of an unimplemented integration.
#[inline(never)]
fn flat_live_control(n:usize,rounds:usize)->(u64,u128,u64,usize){
    assert!(n<=100&&rounds!=0);
    let rows:VecDeque<Message>=(0..n).map(base).collect();
    let (hash,cpu,wall)=timed(|| (0..rounds).map(|_| {
        black_box(&rows).iter().map(old_common).fold(0,u64::wrapping_add)
    }).fold(0,u64::wrapping_add));
    (cpu,wall,black_box(hash),n.max(1)*rounds)
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    match args[1].as_str(){
        "parity"=>{assert_eq!(args.len(),2);parity();}
        "memory"=>{
            assert_eq!(args.len(),6);
            let shape=&args[2];let n=args[3].parse().unwrap();let variant=&args[4];
            let p=match args[5].as_str(){"append"=>false,"prepend"=>true,_=>panic!("direction")};
            match variant.as_str(){"old"=>memory::<OldArchive>(shape,n,variant,p),
                "new"=>memory::<CompactArchive>(shape,n,variant,p),_=>panic!("variant")}
        }
        "bench"=>{
            assert_eq!(args.len(),7);
            let shape=&args[2];let n=args[3].parse().unwrap();let op=&args[4];let variant=&args[5];
            let rounds=args[6].parse().unwrap();
            assert!(matches!(variant.as_str(),"old"|"new"));
            let (cpu,wall,hash,calls)=if op=="flat" {flat_live_control(n,rounds)}
            else {match variant.as_str(){
                "old"=>bench::<OldArchive>(shape,n,op,rounds),
                "new"=>bench::<CompactArchive>(shape,n,op,rounds),_=>panic!("variant")}};
            println!("BENCH,{shape},{n},{op},{variant},{rounds},{calls},{cpu},{wall},{hash}");
        }
        _=>panic!("mode"),
    }
}
