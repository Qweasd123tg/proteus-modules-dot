// Source-linked admitted ConfigSummary retirement + actual local Menu projection.
// No API/IPC/native window or policy bridge. Full native tests staged separately.
#[path="phase_picker_owner.rs"] mod picker_owner;
use picker_owner::Picker as ProviderPicker;
#[path="phase_policy.rs"] mod picker;
use picker::Policy;
#[path="phase_dto.rs"] mod dto;
#[path="phase_a.rs"] mod a;
#[path="phase_b.rs"] mod b;
use dto::{PickerCatalog,PickerEdit,PickerChange};
use proteus_contracts::app_protocol::{config::{ConfigSummary,ConfigModel,ModelOption},settings::{SessionSetting,SessionSettingChoice,SessionSettingControl}};
use proteus_remote::Setting;
use serde::Serialize;
use std::{hint::black_box,time::Instant};

#[derive(Serialize)]
enum Projection {
    Options(Vec<Setting>,bool),
    Providers(PickerCatalog,Vec<Setting>,bool),
    Edit(String,ProviderPicker),
}

// Only allocation instrumentation, not product code. System unchanged.
#[cfg(counted)]
mod meter {
    use std::alloc::{GlobalAlloc,Layout,System};
    use std::sync::atomic::{AtomicUsize,Ordering::Relaxed};
    static LIVE:AtomicUsize=AtomicUsize::new(0);
    static PEAK:AtomicUsize=AtomicUsize::new(0);
    static ALLOC:AtomicUsize=AtomicUsize::new(0);
    static REQUESTED:AtomicUsize=AtomicUsize::new(0);
    struct Counter;
    #[global_allocator] static GLOBAL:Counter=Counter;
    fn add(size:usize){let live=LIVE.fetch_add(size,Relaxed)+size;PEAK.fetch_max(live,Relaxed);ALLOC.fetch_add(1,Relaxed);REQUESTED.fetch_add(size,Relaxed);}
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self,l:Layout)->*mut u8 {
            let p=unsafe{System.alloc(l)};if !p.is_null(){add(l.size())}p
        }
        unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8 {
            let p=unsafe{System.alloc_zeroed(l)};if !p.is_null(){add(l.size())}p
        }
        unsafe fn dealloc(&self,p:*mut u8,l:Layout){
            LIVE.fetch_sub(l.size(),Relaxed);unsafe{System.dealloc(p,l)}
        }
        unsafe fn realloc(&self,p:*mut u8,l:Layout,size:usize)->*mut u8 {
            let q=unsafe{System.realloc(p,l,size)};
            if !q.is_null(){LIVE.fetch_sub(l.size(),Relaxed);add(size)}q
        }
    }
    pub fn snap()->(usize,usize,usize,usize){(LIVE.load(Relaxed),PEAK.load(Relaxed),ALLOC.load(Relaxed),REQUESTED.load(Relaxed))}
    pub fn reset_peak(){PEAK.store(LIVE.load(Relaxed),Relaxed);}
}
#[cfg(not(counted))]
mod meter {
    pub fn snap()->(usize,usize,usize,usize){(0,0,0,0)}
    pub fn reset_peak(){}
}
fn make_choice(value:&str,name:&str,desc:Option<String>)->SessionSettingChoice {
    SessionSettingChoice{value:value.into(),name:name.into(),description:desc}
}
fn select(id:&str,value:&str,options:Vec<SessionSettingChoice>)->SessionSetting{
    SessionSetting{id:id.into(),name:id.into(),category:None,control:SessionSettingControl::Select{value:value.into(),options}}
}
fn make_config(n:usize,shape:&str)->ConfigSummary{
    let mut config=ConfigSummary{
        model:Some(ConfigModel{provider:"gateway".into(),name:"model-00000".into(),label:"Model 00000".into()}),
        ..Default::default()
    };
    let mut legacy=Vec::with_capacity(n.max(1));
    for i in 0..n {
        let id=format!("model-{i:05}");let label=format!("Model {i:05}");
        let d=Some("d".repeat(512));
        if shape!="legacy" {
            config.model_options.push(ModelOption{
                provider:"gateway".into(),name:id.clone(),label:label.clone(),description:d.clone(),hidden:shape=="filtered",
                reasoning_efforts:["low","medium","high"].map(str::to_owned).to_vec(),default_reasoning_effort:Some("medium".into())});
        }
        if shape!="no-legacy" {legacy.push(make_choice(&id,&label,d));}
    }
    if n==0 {legacy.push(make_choice("model-00000","Model 00000",None));}
    config.session_settings.push(select("mode","normal",vec![make_choice("normal","Normal",None)]));
    if shape!="no-legacy" {
        let active=if shape=="filtered"{"missing"}else{"model-00000"};
        config.session_settings.push(select("model",active,legacy));
    }
    config.session_settings.push(select("reasoning_effort","effort:medium",
        vec![make_choice("_default","Default",None),make_choice("effort:low","low",None),
        make_choice("effort:medium","medium",None),make_choice("effort:high","high",None)]));
    config
}
fn admitted(n:usize,shape:&str)->ConfigSummary {
    // Real strict pinned ConfigSummary decoder; body drops before phase as API::get.
    let raw=serde_json::to_vec(&make_config(n,shape)).unwrap();
    serde_json::from_slice(&raw).unwrap()
}
fn edit_for(c:&ConfigSummary,p:&Policy)->Option<PickerEdit>{
    let catalog=a::catalog(c,p);
    if catalog.providers.is_empty(){return None}
    Some(PickerEdit{revision:catalog.revision,provider:0,model:0,change:PickerChange::Visible{visible:false}})
}
// Reachable large routed Providers/editor traffic is distinct from the
// narrower Android direct Options decoder (2MiB input fast-path ceiling).
// Other shapes exercise compatibility/ordinary controls, not prevalence.
fn scenario(mode:&str,shape:&str,n:usize)->&'static str {
    match (mode,shape,n) {
        ("options","routed",4000)=>"routed-4000-options-generic-fallback-stress",
        ("options","legacy",4000)=>"legacy-4000-options-generic-fallback-stress",
        ("options","no-legacy",4000)=>"no-legacy-4000-options-generic-fallback-stress",
        ("providers"|"edit","routed",4000)=>"routed-4000-providers-or-edit-legal-conditional",
        (_,"routed",_)=>"routed-or-empty-ordinary-control",
        _=>"compatibility-control",
    }
}
fn parity(){
    let mut checks=0;
    for (n,shape) in [(0,"routed"),(1,"routed"),(10,"routed"),(128,"routed"),(4000,"routed"),(10,"filtered"),(4000,"filtered"),(10,"no-legacy"),(4000,"no-legacy"),(10,"legacy"),(4000,"legacy")] {
        let c=admitted(n,shape);let mut reduced=c.clone();b::prepare(&mut reduced);
        assert_eq!(c.model_options,reduced.model_options);
        if c.model_options.is_empty(){assert_eq!(c,reduced);}
        for p in [Policy::default(),Policy::fixture("gateway",serde_json::json!({"hidden":["model-00000"],"hidden_efforts":{"model-00000":["low"]},"order":["model-00003"]}))] {
            let edit=edit_for(&c,&p);
            for mode in ["options","providers","edit"] {
                if mode=="edit" && edit.is_none(){continue}
                let aa=a::project(&c,&p,mode,edit.as_ref());let bb=b::project(&reduced,&p,mode,edit.as_ref());
                assert_eq!(serde_json::to_vec(&aa).unwrap(),serde_json::to_vec(&bb).unwrap());checks+=1;
                match &aa {
                    Projection::Options(settings,_) => {
                        let settings_bytes=serde_json::to_vec(settings).unwrap().len();
                        // Body alone beyond the direct decoder ceiling is a
                        // sufficient proof that the generic route is needed.
                        if n==4000 && shape=="routed" {assert!(settings_bytes>2*1024*1024);}
                        println!("payload mode={mode} shape={shape} n={n} settings_json_bytes={settings_bytes} direct_options_body_over_2mib={}",settings_bytes>2*1024*1024);
                    }
                    Projection::Providers(catalog,settings,blocked) => {
                        let reply=serde_json::json!({"type":"providers","chat":"c".repeat(36),"catalog":catalog,"settings":settings,"blocked":blocked});
                        let frame_bytes=serde_json::to_vec(&reply).unwrap().len()+1;
                        if n==4000 && shape=="routed" {assert!(frame_bytes<=4*1024*1024);}
                        println!("payload mode={mode} shape={shape} n={n} providers_frame_bytes={frame_bytes}");
                    }
                    Projection::Edit(..) => {}
                }
            }
        }
        println!("parity_n={n} shape={shape} config_json_bytes={}",serde_json::to_vec(&c).unwrap().len());
    }
    println!("parity_checks={checks}");
}
fn cpu_ns()->u64 {
    let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
    t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
fn memory()->(Option<u64>,Option<u64>){
    fn field(path:&str,name:&str)->Option<u64>{
        std::fs::read_to_string(path).ok()?.lines().find_map(|l|l.strip_prefix(name)?.split_ascii_whitespace().next()?.parse().ok())
    }
    (field("/proc/self/smaps_rollup","Pss_Anon:"),field("/proc/self/status","VmHWM:"))
}
// Bound *only precloned sample inputs*, excluding the one original template,
// one output and allocator overhead. In this fixture each cloned row has two
// 512B descriptions, short <=11B IDs/labels, a 7B provider, three short effort
// IDs and one default; with these generous type-size guards it is <2048B of
// requested clone storage per row. The remaining fixed fields fit 4096B.
// No calibration allocations or input cloning enter the timed phase.
fn clone_batch_limit(n:usize)->(usize,usize) {
    use std::mem::size_of;
    assert!(n<=4000);
    assert!(size_of::<ConfigSummary>()<=2048);
    assert!(size_of::<ModelOption>()<=256);
    assert!(size_of::<SessionSettingChoice>()<=128);
    assert!(size_of::<SessionSetting>()<=256);
    let bound=4096+2048*n;
    let batch_limit=(32usize*1024*1024/bound).max(1);
    (batch_limit,bound)
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    if args[1]=="parity"{parity();return}
    let variant=&args[1];let command=&args[2];let mode=&args[3];let shape=&args[4];
    let n:usize=args[5].parse().unwrap();let repeats:usize=args[6].parse().unwrap();
    assert!(matches!(shape.as_str(),"routed"|"legacy"|"filtered"|"no-legacy"));
    assert!(n<=4000 && repeats>0);
    let scenario=scenario(mode,shape,n);
    let prep:fn(&mut ConfigSummary)=match variant.as_str(){"A"=>a::prepare,"B"=>b::prepare,_=>panic!("variant")};
    let project:fn(&ConfigSummary,&Policy,&str,Option<&PickerEdit>)->Projection=match variant.as_str(){"A"=>a::project,"B"=>b::project,_=>panic!("variant")};
    if command=="memory" || command=="count"{
        assert_eq!(repeats,1);
        let initial=meter::snap();let m0=if command=="memory"{memory()}else{(None,None)};
        let mut c=admitted(n,shape);let p=Policy::default();
        let edit=if mode=="edit"{edit_for(&c,&p)}else{None};
        // Only admitted typed summary and ready policy/edit fixture at baseline.
        let before=meter::snap();let m1=if command=="memory"{memory()}else{(None,None)};
        meter::reset_peak();
        prep(&mut c);
        let retired=meter::snap();let m2=if command=="memory"{memory()}else{(None,None)};
        let out=project(&c,&p,mode,edit.as_ref());
        black_box((&c,&out));
        let projected=meter::snap();let m3=if command=="memory"{memory()}else{(None,None)};
        drop((c,out,p,edit));
        let end=meter::snap();let m4=if command=="memory"{memory()}else{(None,None)};
        println!("variant={variant} command={command} mode={mode} shape={shape} n={n} scenario={scenario} initial={initial:?} before={before:?} retired={retired:?} projected={projected:?} end={end:?} memory_before={m0:?} memory_config={m1:?} memory_retired={m2:?} memory_projected={m3:?} memory_end={m4:?}");
    }else{
        assert_eq!(command,"time");
        let c=admitted(n,shape);let p=Policy::default();
        let edit=if mode=="edit"{edit_for(&c,&p)}else{None};
        let (batch_limit,clone_bound)=clone_batch_limit(n);
        let mut wall=0;let mut cpu=0;let mut remaining=repeats;let mut batches=0;
        // Keep one admitted template outside timing. Build bounded batches,
        // then time only retirement/projection/drop with the same ready policy
        // and edit revision for both variants. One template + at most 32MiB
        // estimated clone storage, not repeats times the entire large catalog.
        while remaining!=0 {
            let count=remaining.min(batch_limit);
            let cs:Vec<_>=(0..count).map(|_|c.clone()).collect();
            let start_cpu=cpu_ns();let start=Instant::now();
            for mut c in cs{
                prep(black_box(&mut c));
                let out=project(black_box(&c),black_box(&p),mode,edit.as_ref());
                black_box((&c,&out));
                drop((c,out));
            }
            wall+=start.elapsed().as_nanos();cpu+=cpu_ns()-start_cpu;
            remaining-=count;batches+=1;
        }
        drop(c);
        println!("variant={variant} mode={mode} shape={shape} n={n} scenario={scenario} repeats={repeats} batch_limit={batch_limit} clone_bound={clone_bound} batches={batches} wall_ns={wall} cpu_ns={cpu}");
    }
}
