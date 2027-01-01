#![allow(dead_code)]
// Host physical ownership phase only; exact wire, no product integration.
#[path = "wire.rs"] mod wire;
#[path = "old_phase.rs"] mod old;
#[path = "hybrid_archive.rs"] mod hybrid;
use std::{alloc::System, collections::VecDeque, hint::black_box, mem::size_of, ops::Range, time::Instant};
use wire::{Message, ChildLink, HistoryCursor, Role, ToolLayout, TurnInfo};
use uuid::Uuid;
use old::OldArchive;
use hybrid::{ArchiveV2, PACK_ARCHIVE_AFTER};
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
    fn emit(self, shape:&str, n:usize, variant:&str, direction:&str, stage:&str, mode:&str) {
        println!("METRIC,{shape},{n},{variant},{direction},{stage},{mode},{},{},{},{},{},{},{},{},{},{},{},{},{}",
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
    fn mode_owner(&self)->&'static str;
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
    fn mode_owner(&self)->&'static str{"flat"}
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
    fn mode_owner(&self)->&'static str{"packed"}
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
impl Owner for ArchiveV2 {
    fn append_page(&mut self,p:Vec<Message>){self.append(p)}
    fn prepend_page(&mut self,p:Vec<Message>){self.prepend(p)}
    fn truncate_owner(&mut self,n:usize){self.truncate(n)}
    fn clear_owner(&mut self){self.clear()}
    fn len_owner(&self)->usize{self.len()}
    fn mode_owner(&self)->&'static str{self.mode()}
    fn metrics(&self)->Metrics{
        let mut m=match self {Self::Flat(a)=>a.metrics(),Self::Packed(a)=>a.metrics()};
        m.owner_inline=size_of::<Self>(); m
    }
    // Mode branch once per whole read. Flat uses the exact old timed body.
    #[inline(never)]
    fn scan_common(&self)->u64 {
        match self {Self::Flat(a)=>a.scan_common(),Self::Packed(a)=>a.scan_common()}
    }
    #[inline(never)]
    fn scan_full(&self,r:Range<usize>)->u64 {
        match self {Self::Flat(a)=>a.scan_full(r),Self::Packed(a)=>a.scan_full(r)}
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
fn check_packed(a:&OldArchive,b:&CompactArchive,n:usize) {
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
        // Exact consuming folds after mixed next/back, in order, not merely
        // a commutative checksum. The old iterator is the per-row oracle.
        for consumed in [0usize,1,64,173] {
            for reverse in [false,true] {
                let mut old=a.rows.range(begin..end);
                let mut new=b.range(begin..end);
                for i in 0..consumed.min(old.len()) {
                    let (w,r)=if i%2==0 {(old.next().unwrap(),new.next().unwrap())}
                        else {(old.next_back().unwrap(),new.next_back().unwrap())};
                    assert!(r.same_wire(w));
                }
                let left=old.len();assert_eq!(new.len(),left);
                let visited=if reverse {
                    new.rfold(0,|count,r|{assert!(r.same_wire(old.next_back().unwrap()));count+1})
                }else{
                    new.fold(0,|count,r|{assert!(r.same_wire(old.next().unwrap()));count+1})
                };
                assert_eq!(visited,left);assert!(old.next().is_none());
            }
        }
    }
}
fn same_flat(a:&Message,b:&Message)->bool {
    a==b && a.turn.as_ref().and_then(|t|t.tps).map(f64::to_bits)
        == b.turn.as_ref().and_then(|t|t.tps).map(f64::to_bits)
}
fn check(a:&OldArchive,b:&ArchiveV2,n:usize) {
    assert_eq!(a.len_owner(),n);assert_eq!(b.len_owner(),n);
    match b {
        ArchiveV2::Packed(p)=>check_packed(a,p,n),
        ArchiveV2::Flat(f)=>{
            assert_eq!(f.rows.len(),n);
            assert!(a.rows.iter().zip(&f.rows).all(|(a,b)|same_flat(a,b)));
            assert!(a.rows.iter().rev().zip(f.rows.iter().rev()).all(|(a,b)|same_flat(a,b)));
            for (i,w) in a.rows.iter().enumerate(){assert!(same_flat(w,f.rows.get(i).unwrap()));}
            assert!(f.rows.get(n).is_none());
            for begin in (0..=n).step_by(97) {
                let end=(begin+173).min(n);
                assert_eq!(a.scan_full(begin..end),f.scan_full(begin..end));
                let mut x=a.rows.range(begin..end);let mut y=f.rows.range(begin..end);
                while x.len()!=0{
                    assert_eq!(x.len(),y.len());
                    let (u,v)=if x.len()%2==0 {(x.next().unwrap(),y.next().unwrap())}
                        else {(x.next_back().unwrap(),y.next_back().unwrap())};
                    assert!(same_flat(u,v));
                }
                assert!(y.next().is_none()&&y.next_back().is_none());
            }
        }
    }
    assert_eq!(a.scan_common(),b.scan_common());assert_eq!(a.scan_full(0..n),b.scan_full(0..n));
    let am=a.metrics();let bm=b.metrics();
    assert_eq!(am.leaf_bytes,bm.leaf_bytes);assert_eq!(am.leaf_owners,bm.leaf_owners);assert_eq!(am.policy(),bm.policy());
}
fn expected_mode(n:usize)->&'static str {if n>PACK_ARCHIVE_AFTER {"packed"}else{"flat"}}
fn one_page(shape:&str,first:usize,n:usize)->Vec<Message> {
    let mut p=pages_from(shape,first,n);
    assert_eq!(p.len(),1);p.pop().unwrap()
}
fn crossing<A:Owner>(shape:&str,n:usize,count:usize,prepend:bool)->(A,Vec<Message>) {
    assert!(count!=0&&count<=100);
    let first=if prepend{count}else{0};
    let incoming=if prepend{0}else{n};
    (build::<A>(pages_from(shape,first,n),prepend),one_page(shape,incoming,count))
}
const SHAPES:[(&str,usize);22]=[
    ("plain",0),("plain",1),("plain",100),("plain",5000),("plain",50000),
    ("tool",15),("tool",16),("tool",99),("tool",100),("tool",5000),("tool",50000),("mixed",5000),("full",5000),("unicode",100),
    ("plain",4095),("plain",4096),("plain",4097),("tool",4095),("tool",4096),("tool",4097),("full",4096),("full",4097),
];
fn parity(){
    let (core,block,packed)=packed::layout();
    println!("LAYOUT,{},{},{},{core},{block},{packed},{}",size_of::<Message>(),size_of::<OldArchive>(),size_of::<HistoryCursor>(),size_of::<ArchiveV2>());
    for (shape,n) in SHAPES {
        for prepend in [false,true] {
            let mut a=build::<OldArchive>(pages(shape,n),prepend);
            let mut b=build::<ArchiveV2>(pages(shape,n),prepend);
            assert_eq!(b.mode(),expected_mode(n));check(&a,&b,n);
            let hash=a.scan_full(0..n);
            let leaf=a.metrics().leaf_bytes;
            let k=keep(n);a.truncate_owner(k);b.truncate_owner(k);
            assert_eq!(b.mode(),if k==0{"flat"}else{expected_mode(n)});check(&a,&b,k);
            a.clear_owner();b.clear_owner();assert_eq!(b.mode(),"flat");check(&a,&b,0);
            println!("PARITY,{shape},{n},{},{hash},{leaf},{}",if prepend{"prepend"}else{"append"},expected_mode(n));
        }
    }
    // Real one-page physical prepend threshold (old branch count>=16 AND
    // count<=existing owner). Existing100 archived rows, fresh disjoint
    // page15/16/99/100, no live-slide or whole Thread claim.
    for n in [15usize,16,99,100] {
        let mut a=build::<OldArchive>(pages_from("tool",n,100),true);
        let mut b=build::<ArchiveV2>(pages_from("tool",n,100),true);
        // Fresh constructor for each lane; String::clone can shrink capacity.
        let page=|| (0..n).map(|i|message("tool",i,n+100)).collect::<Vec<_>>();
        a.prepend_page(page());b.prepend_page(page());
        assert_eq!(b.mode(),"flat");check(&a,&b,n+100);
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
        check_packed(&a,&b,a.len_owner());
    }
    for k in [401,201,100,99,35,1,0]{
        a.truncate_owner(k);b.truncate_owner(k);check_packed(&a,&b,k);
    }
    println!("MUTATION,both-ends,rewind,clear,exact");
    hybrid_parity();
}
fn hybrid_parity(){
    // Below/at/above the one fixed boundary, both directions; actual source
    // page sizes. Existing oldest row's owned buffers must survive promotion.
    for shape in ["plain","tool","full"] {
        for (n,count) in [(3996usize,100usize),(4095,1),(4096,1),(4090,100)] {
            for prepend in [false,true] {
                let (mut a,pa)=crossing::<OldArchive>(shape,n,count,prepend);
                let (mut b,pb)=crossing::<ArchiveV2>(shape,n,count,prepend);
                assert_eq!(b.mode(),"flat");check(&a,&b,n);
                let (id,text)=match &b {ArchiveV2::Flat(f)=>(f.rows[0].id.as_ptr(),f.rows[0].text.as_ptr()),_=>unreachable!()};
                // Empty pages do not initiate migration.
                a.append_page(Vec::new());b.append_page(Vec::new());
                assert_eq!(b.mode(),"flat");check(&a,&b,n);
                if prepend {a.prepend_page(pa);b.prepend_page(pb);}
                else{a.append_page(pa);b.append_page(pb);}
                let mode=expected_mode(n+count);assert_eq!(b.mode(),mode);check(&a,&b,n+count);
                let at=if prepend{count}else{0};
                match &b {
                    ArchiveV2::Flat(f)=>{assert_eq!(f.rows[at].id.as_ptr(),id);assert_eq!(f.rows[at].text.as_ptr(),text);}
                    ArchiveV2::Packed(p)=>{let r=p.get(at).unwrap();assert_eq!(r.id().as_ptr(),id);assert_eq!(r.text().as_ptr(),text);}
                }
                println!("CROSS_PARITY,{shape},{n},{count},{},{mode},{},{}",if prepend{"prepend"}else{"append"},a.scan_full(0..n+count),a.metrics().leaf_bytes);
            }
        }
    }
    // Nonempty packed rewind stays packed; zero rewind/clear restores the
    // old flat lane. Refill both ends, never repeat promote while nonempty.
    for shape in ["plain","tool","full"] {
        for k in [100usize,1,0] {
            let mut a=build::<OldArchive>(pages(shape,5000),true);
            let mut b=build::<ArchiveV2>(pages(shape,5000),true);
            assert_eq!(b.mode(),"packed");check(&a,&b,5000);
            a.truncate_owner(k);b.truncate_owner(k);
            let mode=if k==0{"flat"}else{"packed"};
            assert_eq!(b.mode(),mode);check(&a,&b,k);
            let first_hash=a.scan_full(0..k);let first_common=a.scan_common();
            a.append_page(one_page(shape,10000,1));b.append_page(one_page(shape,10000,1));
            assert_eq!(b.mode(),mode);check(&a,&b,k+1);let append_hash=a.scan_full(0..k+1);
            a.prepend_page(one_page(shape,20000,1));b.prepend_page(one_page(shape,20000,1));
            assert_eq!(b.mode(),mode);check(&a,&b,k+2);let prepend_hash=a.scan_full(0..k+2);
            let prepend_only_hash=first_hash.wrapping_add(prepend_hash.wrapping_sub(append_hash));
            println!("REWIND_PARITY,{shape},{k},{mode},{first_hash},{first_common},{append_hash},{prepend_only_hash},{prepend_hash}");
            a.clear_owner();b.clear_owner();assert_eq!(b.mode(),"flat");check(&a,&b,0);
            if k==0 {
                for (pa,pb) in pages(shape,4097).into_iter().zip(pages(shape,4097)) {
                    a.append_page(pa);b.append_page(pb);assert_eq!(b.mode(),expected_mode(a.len_owner()));
                }
                check(&a,&b,4097);a.clear_owner();b.clear_owner();check(&a,&b,0);
            }
        }
    }
    // Repeated fixed-size append/truncate and prepend/truncate after a large
    // rewind; latter intentionally rotates retained logical rows. Exact
    // order is checked for both without extra per-row hot test counters.
    for shape in ["plain","tool","full"] {
        for k in [0usize,1,100] {
            for prepend in [false,true] {
                let mut a=build::<OldArchive>(pages(shape,5000),true);
                let mut b=build::<ArchiveV2>(pages(shape,5000),true);
                a.truncate_owner(k);b.truncate_owner(k);
                for i in 0..200 {
                    if prepend {
                        a.prepend_page(one_page(shape,10000+i,1));b.prepend_page(one_page(shape,10000+i,1));
                    }else{
                        a.append_page(one_page(shape,10000+i,1));b.append_page(one_page(shape,10000+i,1));
                    }
                    a.truncate_owner(k);b.truncate_owner(k);
                    assert_eq!(b.mode(),if k==0{"flat"}else{"packed"});check(&a,&b,k);
                }
                println!("CYCLE_PARITY,{shape},{k},{},200,{}",if prepend{"prepend"}else{"append"},a.scan_full(0..k));
            }
        }
    }
    // Wide packed prefix followed by fully populated receiver-only rows.
    let mut a=build::<OldArchive>(pages("plain",4097),false);
    let mut b=build::<ArchiveV2>(pages("plain",4097),false);
    a.append_page(one_page("full",4097,100));b.append_page(one_page("full",4097,100));
    assert_eq!(b.mode(),"packed");check(&a,&b,4197);
    let active=a.scan_full(0..4197);
    a.truncate_owner(4095);b.truncate_owner(4095);check(&a,&b,4095);assert_eq!(b.mode(),"packed");
    let rewind=a.scan_full(0..4095);
    println!("LATE_DENSE_PARITY,4197,4095,{active},{rewind}");
    a.clear_owner();b.clear_owner();assert_eq!(b.mode(),"flat");check(&a,&b,0);
}
fn memory<A:Owner>(shape:&str,n:usize,variant:&str,prepend:bool){
    let mut a=build::<A>(pages(shape,n),prepend);
    let direction=if prepend{"prepend"}else{"append"};
    a.metrics().emit(shape,n,variant,direction,"active",a.mode_owner());
    a.truncate_owner(keep(n));a.metrics().emit(shape,n,variant,direction,"rewind",a.mode_owner());
    a.clear_owner();a.metrics().emit(shape,n,variant,direction,"clear",a.mode_owner());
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
        "cross-append1"|"cross-prepend1"|"cross-append100"|"cross-prepend100"=>{
            let prepend=op.starts_with("cross-prepend");
            let count=if op.ends_with("100"){100}else{1};
            assert!((n+count).saturating_mul(rounds)<=200_000);
            let (mut owners,incoming):(Vec<A>,Vec<Vec<Message>>)=
                (0..rounds).map(|_|crossing::<A>(shape,n,count,prepend)).unzip();
            let (_,cpu,wall)=timed(||for(a,p)in owners.iter_mut().zip(incoming){
                if prepend{black_box(a).prepend_page(p);}else{black_box(a).append_page(p);}
            });
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==n+count));black_box(&owners);
            (cpu,wall,black_box(sum),rounds)
        }
        "post-rewind-append"|"post-rewind-prepend"=>{
            assert!(n<=100&&5000usize.saturating_mul(rounds)<=200_000);
            let mut owners:Vec<_>=(0..rounds).map(|_|{
                let mut a=build::<A>(pages(shape,5000),true);a.truncate_owner(n);a
            }).collect();
            let prepend=op=="post-rewind-prepend";
            let first=if prepend{20000}else{10000};
            let incoming:Vec<_>=(0..rounds).map(|_|one_page(shape,first,1)).collect();
            let (_,cpu,wall)=timed(||for(a,p)in owners.iter_mut().zip(incoming){
                if prepend{black_box(a).prepend_page(p);}else{black_box(a).append_page(p);}
            });
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==n+1));black_box(&owners);
            (cpu,wall,black_box(sum),rounds)
        }
        "post-rewind-append-cycle"|"post-rewind-prepend-cycle"=>{
            assert!(n<=100&&rounds<=200_000);
            let mut a=build::<A>(pages(shape,5000),true);a.truncate_owner(n);
            let prepend=op=="post-rewind-prepend-cycle";
            let incoming:Vec<_>=(0..rounds).map(|i|one_page(shape,10000+i,1)).collect();
            let (_,cpu,wall)=timed(||for p in incoming {
                if prepend{black_box(&mut a).prepend_page(p);}else{black_box(&mut a).append_page(p);}
                black_box(&mut a).truncate_owner(n);
            });
            assert_eq!(a.len_owner(),n);
            (cpu,wall,black_box(a.scan_full(0..n)),rounds)
        }
        "post-rewind-iterate"|"post-rewind-range"=>{
            assert!(n>0&&n<=100);
            let mut a=build::<A>(pages(shape,5000),true);a.truncate_owner(n);
            let width=64.min(n);
            let probes:Vec<_>=if op=="post-rewind-range" {
                (0..rounds).map(|i|{let start=i.wrapping_mul(104729)%(n-width+1);start..start+width}).collect()
            }else{Vec::new()};
            black_box(a.scan_common());black_box(a.scan_full(0..n));
            let (hash,cpu,wall)=timed(||if op=="post-rewind-iterate"{
                (0..rounds).map(|_|black_box(&a).scan_common()).fold(0,u64::wrapping_add)
            }else{probes.iter().map(|r|black_box(&a).scan_full(black_box(r.clone()))).fold(0,u64::wrapping_add)});
            let units=if op=="post-rewind-iterate"{n*rounds}else{width*rounds};
            (cpu,wall,black_box(hash),units)
        }
        "late-dense-append"=>{
            assert_eq!(n,4097);assert!((n+100).saturating_mul(rounds)<=200_000);
            let mut owners:Vec<_>=(0..rounds).map(|_|build::<A>(pages("plain",n),false)).collect();
            let incoming:Vec<_>=(0..rounds).map(|_|one_page("full",n,100)).collect();
            let (_,cpu,wall)=timed(||for(a,p)in owners.iter_mut().zip(incoming){black_box(a).append_page(p);});
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==n+100));black_box(&owners);
            (cpu,wall,black_box(sum),rounds)
        }
        "late-dense-range"=>{
            assert_eq!(n,4197);
            let mut a=build::<A>(pages("plain",4097),false);a.append_page(one_page("full",4097,100));
            let probes:Vec<_>=(0..rounds).map(|i|{let start=4033+i.wrapping_mul(104729)%101;start..start+64}).collect();
            black_box(a.scan_full(4033..4197));
            let (hash,cpu,wall)=timed(||probes.iter().map(|r|black_box(&a).scan_full(black_box(r.clone()))).fold(0,u64::wrapping_add));
            (cpu,wall,black_box(hash),64*rounds)
        }
        "late-dense-rewind"=>{
            assert_eq!(n,4197);assert!(n.saturating_mul(rounds)<=200_000);
            let mut owners:Vec<_>=(0..rounds).map(|_|{
                let mut a=build::<A>(pages("plain",4097),false);a.append_page(one_page("full",4097,100));a
            }).collect();
            let (_,cpu,wall)=timed(||for a in &mut owners {black_box(a).truncate_owner(4095);});
            let sum=owners.iter().map(|a|a.scan_full(0..a.len_owner())).fold(0,u64::wrapping_add);
            assert!(owners.iter().all(|a|a.len_owner()==4095));black_box(&owners);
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
                "new"=>memory::<ArchiveV2>(shape,n,variant,p),_=>panic!("variant")}
        }
        "bench"=>{
            assert_eq!(args.len(),7);
            let shape=&args[2];let n=args[3].parse().unwrap();let op=&args[4];let variant=&args[5];
            let rounds=args[6].parse().unwrap();
            assert!(matches!(variant.as_str(),"old"|"new"));
            let (cpu,wall,hash,calls)=if op=="flat" {flat_live_control(n,rounds)}
            else {match variant.as_str(){
                "old"=>bench::<OldArchive>(shape,n,op,rounds),
                "new"=>bench::<ArchiveV2>(shape,n,op,rounds),_=>panic!("variant")}};
            println!("BENCH,{shape},{n},{op},{variant},{rounds},{calls},{cpu},{wall},{hash}");
        }
        _=>panic!("mode"),
    }
}
