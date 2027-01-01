//! Source-linked skill-pack V1 final membership + stable sort phase.
//! Actual SkillDocument/SkillSource type and exact current old/new operation.
//! Owned inputs cloned outside clocks; output drop outside clock. No FS/YAML,
//! application/IPC or physical memory claim. Settings only uses actual Vec<String>.
#![allow(dead_code)]
use std::{path::PathBuf,hint::black_box,time::Instant};
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum SkillSource {
    User,
    Project,
    Plugin,
}

impl SkillSource {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::User => "user",
            Self::Project => "project",
            Self::Plugin => "plugin",
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct SkillDocument {
    pub(crate) id: String,
    pub(crate) enabled: bool,
    pub(crate) name: String,
    pub(crate) description: String,
    pub(crate) body: String,
    pub(crate) path: PathBuf,
    pub(crate) source: SkillSource,
}


struct Settings { disabled: Vec<String> }
mod before {
    use super::*;
    pub(super) fn run(mut skills:Vec<SkillDocument>,settings:&Settings)->Vec<SkillDocument> {
    for skill in &mut skills {
        skill.enabled &= !settings.disabled.contains(&skill.id);
    }
    skills.sort_by(|a, b| a.id.cmp(&b.id));
        skills
    }
}
mod after {
    use super::*;
// The complete catalog already needs stable identity order. For a wide
// disabled list, search that small sorted catalog rather than scanning the
// whole list once per document or retaining a second membership index.
fn sort_and_disable(skills: &mut [SkillDocument], disabled: &[String]) {
    if skills.len() <= 8 || disabled.len() <= 8 {
        for skill in skills.iter_mut() {
            skill.enabled &= !disabled.contains(&skill.id);
        }
        skills.sort_by(|a, b| a.id.cmp(&b.id));
        return;
    }

    skills.sort_by(|a, b| a.id.cmp(&b.id));
    let mut enabled = skills.iter().filter(|skill| skill.enabled).count();
    if enabled == 0 {
        return;
    }
    for id in disabled {
        let first = skills.partition_point(|skill| skill.id.as_str() < id.as_str());
        // A duplicate identity can occur in explicitly supplied package
        // roots. Disable its entire equal range, keeping stable source order.
        for skill in &mut skills[first..] {
            if skill.id != *id {
                break;
            }
            if skill.enabled {
                skill.enabled = false;
                enabled -= 1;
            }
        }
        // A stale/duplicate tail cannot affect an entirely disabled catalog.
        if enabled == 0 {
            break;
        }
    }
}

    pub(super) fn run(mut skills:Vec<SkillDocument>,settings:&Settings)->Vec<SkillDocument> {
        sort_and_disable(&mut skills,&settings.disabled);
        skills
    }
}
#[derive(Clone,Copy)]
enum Documents { SortedProject, ReversePlugin, Duplicates, AllFalse, SparseEnabled, SelectedBody }
#[derive(Clone,Copy)]
enum Disabled { Empty, First, Stale, VariedStale, Mixed, AllEarly, AllLate, Duplicate, ThresholdMixedDuplicate }
struct Scenario { name:&'static str, docs:Vec<SkillDocument>, settings:Settings, repeats:usize }
fn doc_id(index:usize)->String { format!("catalog-skill-{:06}",index*1000) }
fn documents(count:usize,style:Documents)->Vec<SkillDocument> {
    let mut docs=(0..count).map(|index| {
        let project=matches!(style,Documents::SortedProject|Documents::SelectedBody);
        let name=if matches!(style,Documents::Duplicates)&&index%7==0 {
            "review".to_owned()
        } else { doc_id(index) };
        let id=if project {name.clone()}else{format!("kit:{name}")};
        let path=if project {
            PathBuf::from(format!("/fixture/workspace/.proteus/skills/{name}/SKILL.md"))
        } else if matches!(style,Documents::Duplicates|Documents::SparseEnabled) {
            // Explicit typed package roots with the same ID may supply
            // duplicate skill IDs from different physical directories.
            PathBuf::from(format!("/fixture/plugins/kit-{index:03}/skills/{name}/SKILL.md"))
        } else {
            PathBuf::from(format!("/fixture/plugins/kit/skills/{name}/SKILL.md"))
        };
        let enabled=match style {
            Documents::AllFalse=>false,
            Documents::SparseEnabled=>index==count.saturating_sub(1),
            Documents::Duplicates=>index%5!=0,
            _=>true,
        };
        let selected=matches!(style,Documents::SelectedBody)&&index==0;
        SkillDocument {
            id,enabled,name,
            description:format!("Inspect source and verify skill {index}"),
            body:if selected {"Review source and verify changes.\n".repeat(2048)}else{String::new()},
            path,source:if project{SkillSource::Project}else{SkillSource::Plugin},
        }
    }).collect::<Vec<_>>();
    if !matches!(style,Documents::SortedProject|Documents::SelectedBody) { docs.reverse(); }
    docs
}
fn disabled_ids(docs:&[SkillDocument],style:Disabled,count:usize)->Vec<String> {
    let plugin=docs.first().is_some_and(|doc|matches!(doc.source,SkillSource::Plugin));
    let stale=|i:usize| {
        // Equal length/common prefix and interspersed lexical misses; never
        // equal to the active IDs, which are multiples of 1000.
        let mut n=(i*7919)%128_000;if n%1000==0 {n+=1;}
        if plugin{format!("kit:catalog-skill-{n:06}")}else{format!("catalog-skill-{n:06}")}
    };
    let mut ids=match style {
        Disabled::Empty=>Vec::new(),
        Disabled::First=>docs.iter().take(1).map(|x|x.id.clone()).collect(),
        Disabled::Stale=>(0..count).map(stale).collect(),
        Disabled::VariedStale=>(0..count).map(|i| match i%4{
            0=>format!("x{i}"),
            1=>format!("removed-plugin-{}-{i:06}","long".repeat(8)),
            2=>format!("obsolete-界-{i}"),
            _=>stale(i),
        }).collect(),
        Disabled::Mixed=>(0..count).map(|i|{
            if !docs.is_empty()&&i%17==0 {docs[i%docs.len()].id.clone()}else{stale(i)}
        }).collect(),
        Disabled::AllEarly=>{
            let mut v=docs.iter().map(|x|x.id.clone()).collect::<Vec<_>>();
            v.extend((0..count).map(stale));v
        },
        Disabled::AllLate=>{
            let mut v=(0..count).map(stale).collect::<Vec<_>>();
            v.extend(docs.iter().map(|x|x.id.clone()));v
        },
        Disabled::Duplicate=>vec!["kit:review".to_owned();count],
        Disabled::ThresholdMixedDuplicate=>{
            // Exactly nine supplied IDs: active matches, repeated disabled
            // IDs, an equal-ID document run, pre-disabled documents and misses.
            assert_eq!(docs.len(),9);assert_eq!(count,9);
            vec![docs[1].id.clone(),stale(0),docs[4].id.clone(),
                docs[1].id.clone(),stale(1),docs[8].id.clone(),
                stale(0),docs[0].id.clone(),stale(2)]
        },
    };
    if matches!(style,Disabled::VariedStale) && count>=9 { ids[count-1]="".to_owned(); }
    ids
}
fn scenario(name:&'static str,docs_n:usize,docs_style:Documents,disabled_style:Disabled,disabled_n:usize,repeats:usize)->Scenario {
    let docs=documents(docs_n,docs_style);
    let settings=Settings{disabled:disabled_ids(&docs,disabled_style,disabled_n)};
    Scenario{name,docs,settings,repeats}
}
fn scenarios()->Vec<Scenario> {
    use Documents::*;use Disabled::*;
    vec![
        scenario("empty",0,SortedProject,Empty,0,250_000),
        scenario("empty-wide",0,SortedProject,Stale,10_000,250_000),
        scenario("one-empty",1,SortedProject,Empty,0,100_000),
        scenario("one-match",1,SortedProject,First,1,100_000),
        scenario("one-wide-stale",1,SortedProject,Stale,10_000,500),
        scenario("eight-eight",8,ReversePlugin,Stale,8,40_000),
        scenario("eight-nine",8,ReversePlugin,Stale,9,40_000),
        scenario("nine-eight",9,ReversePlugin,Stale,8,40_000),
        scenario("nine-nine",9,ReversePlugin,Stale,9,40_000),
        scenario("nine-nine-all-hit",9,ReversePlugin,AllEarly,0,40_000),
        scenario("nine-nine-all-hit-duplicates",9,Duplicates,AllEarly,0,40_000),
        scenario("nine-nine-mixed-duplicates",9,Duplicates,ThresholdMixedDuplicate,9,40_000),
        scenario("sixteen-one",16,SortedProject,First,1,20_000),
        scenario("sixteen-128",16,ReversePlugin,Mixed,128,3_000),
        scenario("sixteen-wide-stale",16,ReversePlugin,Stale,10_000,100),
        scenario("catalog128-empty",128,SortedProject,Empty,0,3_000),
        scenario("catalog128-one",128,ReversePlugin,First,1,3_000),
        scenario("catalog128-eight",128,ReversePlugin,Stale,8,2_000),
        scenario("catalog128-nine",128,ReversePlugin,Stale,9,2_000),
        scenario("catalog128-128-mixed",128,ReversePlugin,Mixed,128,500),
        scenario("catalog128-1000-stale",128,ReversePlugin,Stale,1_000,100),
        scenario("catalog128-4000-stale",128,SortedProject,Stale,4_000,40),
        scenario("catalog128-10000-stale",128,SortedProject,Stale,10_000,18),
        scenario("catalog128-wide-varied",128,ReversePlugin,VariedStale,10_000,24),
        scenario("catalog128-wide-mixed",128,ReversePlugin,Mixed,10_000,24),
        scenario("catalog128-all-early",128,ReversePlugin,AllEarly,10_000,200),
        scenario("catalog128-all-late",128,ReversePlugin,AllLate,10_000,18),
        scenario("catalog128-all-initially-false",128,AllFalse,Stale,10_000,18),
        scenario("catalog128-sparse-enabled",128,SparseEnabled,Stale,10_000,18),
        scenario("catalog128-duplicate-docs-and-ids",128,Duplicates,Duplicate,10_000,18),
        scenario("selected-body-small",12,SelectedBody,First,1,1_000),
    ]
}
// This separate deterministic source model counts membership comparisons;
// sorting comparisons are not included. Actual timed functions are uninstrumented.
fn model(s:&Scenario,after:bool)->(Vec<SkillDocument>,usize) {
    let mut docs=s.docs.clone();let disabled=&s.settings.disabled;let mut checks=0;
    if !after||docs.len()<=8||disabled.len()<=8 {
        for doc in &mut docs {
            let blocked=disabled.iter().any(|id|{checks+=1;id==&doc.id});
            doc.enabled&=!blocked;
        }
        docs.sort_by(|a,b|a.id.cmp(&b.id));
    } else {
        docs.sort_by(|a,b|a.id.cmp(&b.id));
        let mut enabled=docs.iter().filter(|x|x.enabled).count();
        if enabled!=0 {
            for id in disabled {
                let first=docs.partition_point(|doc|{checks+=1;doc.id.as_str()<id.as_str()});
                for doc in &mut docs[first..] {
                    checks+=1;
                    if doc.id!=*id {break;}
                    if doc.enabled {doc.enabled=false;enabled-=1;}
                }
                if enabled==0 {break;}
            }
        }
    }
    (docs,checks)
}
fn parity(s:&Scenario) {
    let a=before::run(s.docs.clone(),&s.settings);
    let b=after::run(s.docs.clone(),&s.settings);
    let (am,ac)=model(s,false);let (bm,bc)=model(s,true);
    assert!(a==b&&a==am&&b==bm,"{}",s.name);
    let enabled=a.iter().filter(|x|x.enabled).count();
    println!("parity {} docs={} disabled={} enabled={} old_comparisons={} new_comparisons={}",
        s.name,a.len(),s.settings.disabled.len(),enabled,ac,bc);
}
fn input_bytes(s:&Scenario)->usize {
    s.docs.len()*std::mem::size_of::<SkillDocument>()+
        s.docs.iter().map(|x|x.id.len()+x.name.len()+x.description.len()+x.body.len()+x.path.as_os_str().len()).sum::<usize>()+4096
}
fn run(s:&Scenario,b:bool,docs:Vec<SkillDocument>)->Vec<SkillDocument> {
    if b {after::run(docs,&s.settings)} else {before::run(docs,&s.settings)}
}

// Harness-only Linux x86_64 clock ABI; no production unsafe or new pins.
// ThreadCPUTime avoids schedstat accounting quantization in short batches.
#[cfg(not(all(target_os = "linux", target_arch = "x86_64", target_pointer_width = "64")))]
compile_error!("phase timing requires x86_64 Linux");
#[repr(C)]
struct ThreadTimespec { sec: i64, nsec: i64 }
unsafe extern "C" { fn clock_gettime(clockid: i32, tp: *mut ThreadTimespec) -> i32; }
fn cpu_ns() -> u64 {
    // Linux CLOCK_THREAD_CPUTIME_ID = 3.
    let mut t = ThreadTimespec { sec: 0, nsec: 0 };
    assert_eq!(unsafe { clock_gettime(3, &mut t) }, 0);
    assert!(t.sec >= 0 && (0..1_000_000_000).contains(&t.nsec));
    (t.sec as u64)*1_000_000_000 + t.nsec as u64
}


fn sample(s:&Scenario,b:bool)->(f64,f64) {
    let cap=(32*1024*1024/input_bytes(s)).max(1);
    let mut remaining=s.repeats;
    let mut wall=0u128;
    let mut cpu=0u64;
    while remaining!=0 {
        let n=remaining.min(cap);
        let inputs:Vec<_>=(0..n).map(|_|s.docs.clone()).collect();
        let mut outputs=Vec::with_capacity(n);
        let c=cpu_ns();let w=Instant::now();
        for docs in inputs {outputs.push(black_box(run(s,b,black_box(docs))));}
        wall+=w.elapsed().as_nanos();cpu+=cpu_ns()-c;
        black_box(&outputs);drop(outputs);
        remaining-=n;
    }
    (cpu as f64/s.repeats as f64,wall as f64/s.repeats as f64)
}

#[cfg(counted)]
mod alloc_count {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
    pub struct Counter;
    #[global_allocator]
    static ALLOCATOR: Counter = Counter;
    static LIVE: AtomicU64 = AtomicU64::new(0);
    static PEAK: AtomicU64 = AtomicU64::new(0);
    static CALLS: AtomicU64 = AtomicU64::new(0);
    static BYTES: AtomicU64 = AtomicU64::new(0);
    static FREE: AtomicU64 = AtomicU64::new(0);
    fn allocated(n: usize) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(n as u64, Relaxed);
        let now = LIVE.fetch_add(n as u64, Relaxed) + n as u64;
        PEAK.fetch_max(now, Relaxed);
    }
    fn freed(n: usize) {
        FREE.fetch_add(n as u64, Relaxed);
        LIVE.fetch_sub(n as u64, Relaxed);
    }
    // Harness-only allocator instrumentation; product patch has no unsafe code.
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self, l: Layout) -> *mut u8 {
            let p = unsafe { System.alloc(l) };
            if !p.is_null() { allocated(l.size()); }
            p
        }
        unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
            let p = unsafe { System.alloc_zeroed(l) };
            if !p.is_null() { allocated(l.size()); }
            p
        }
        unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
            freed(l.size());
            unsafe { System.dealloc(p, l) }
        }
        unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
            let out = unsafe { System.realloc(p, l, n) };
            if !out.is_null() {
                freed(l.size());
                allocated(n);
            }
            out
        }
    }
    pub fn begin() -> u64 {
        let base = LIVE.load(Relaxed);
        PEAK.store(base, Relaxed);
        CALLS.store(0, Relaxed);
        BYTES.store(0, Relaxed);
        FREE.store(0, Relaxed);
        base
    }
    pub fn snapshot() -> [u64; 5] {
        [CALLS.load(Relaxed), BYTES.load(Relaxed), FREE.load(Relaxed),
         LIVE.load(Relaxed), PEAK.load(Relaxed)]
    }
}




fn main() {
    let mut cli=std::env::args().skip(1);
    let mode=cli.next().expect("parity | time | count");
    let selected=cli.next().unwrap_or_else(||"all".to_owned());
    let all=scenarios();
    let selected:Vec<_>=all.iter().filter(|s|selected=="all"||selected==s.name).collect();
    assert!(!selected.is_empty());
    match mode.as_str() {
        "parity"=>for s in selected {parity(s);},
        "time"=>{
            assert!(!cfg!(counted));assert_eq!(selected.len(),1);
            let s=selected[0];parity(s);let _=sample(s,false);let _=sample(s,true);
            for t in 0..9 {
                let order=match t%3 {
                    0=>[("A1",false),("A2",false),("B",true)],
                    1=>[("A2",false),("B",true),("A1",false)],
                    _=>[("B",true),("A1",false),("A2",false)],
                };
                for(arm,b)in order {
                    let(c,w)=sample(s,b);
                    println!("time {} {} {} repeats={} cpu_ns={:.3} wall_ns={:.3}",s.name,t,arm,s.repeats,c,w);
                }
            }
        }
        "count"=>{
            #[cfg(not(counted))]
            panic!("counting ELF required");
            #[cfg(counted)]
            {
                let b=match cli.next().as_deref(){Some("A")=>false,Some("B")=>true,_=>panic!("select A or B")};
                assert_eq!(selected.len(),1);let s=selected[0];
                let input=s.docs.clone();let base=alloc_count::begin();
                let output=black_box(run(s,b,black_box(input)));
                let live=alloc_count::snapshot();drop(output);let end=alloc_count::snapshot();
                println!("count {} variant={} baseline={} retained={:?} after_drop={:?}",s.name,if b{"B"}else{"A"},base,live,end);
            }
        }
        _=>panic!("mode"),
    }
}
