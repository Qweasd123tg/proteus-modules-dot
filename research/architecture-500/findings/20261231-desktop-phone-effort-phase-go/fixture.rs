// Source-linked exact local Menu/effort validation phase. No network or UI.
// ConfigSummary and Setting/Choice/Error are the actual cached pinned crates.
#[path="phase_picker_owner.rs"] mod picker_owner;
use picker_owner::Picker as ProviderPicker;
#[path="phase_policy.rs"] mod picker;
use picker::Policy;
#[path="phase_a.rs"] mod a;
#[path="phase_b.rs"] mod b;
use proteus_contracts::app_protocol::{AppSessionActivity,AppSessionActivityStatus,config::{ConfigSummary,ConfigModel,ModelOption},settings::{SessionSetting,SessionSettingChoice,SessionSettingControl,SessionSettingUpdate}};
use proteus_remote::{Error,Setting};
use sha2::{Digest,Sha256};
use std::{hint::black_box,time::Instant};
fn choice(value:&str,name:&str,description:Option<String>)->SessionSettingChoice { SessionSettingChoice{value:value.into(),name:name.into(),description} }
fn row(id:&str,value:&str,options:Vec<SessionSettingChoice>)->SessionSetting {SessionSetting{id:id.into(),name:id.into(),category:None,control:SessionSettingControl::Select{value:value.into(),options}}}
fn config(n:usize)->ConfigSummary {
    // One active configured API-key-compatible provider. Compact legal large
    // catalog with real model-option and active legacy-choice ownership.
    // Reverse versions exercise actual per-provider sort. No invalid fixture ids.
    let mut cfg=ConfigSummary{model:Some(ConfigModel{provider:"openrouter".into(),name:"m-000000000".into(),label:"m-000000000".into()}),..Default::default()};
    let mut options=Vec::new();
    for i in (0..n).rev(){
        let id=format!("m-{i:09}");
        let description=Some("x".repeat(512));
        cfg.model_options.push(ModelOption{provider:"openrouter".into(),name:id.clone(),label:id.clone(),description:description.clone(),hidden:false,reasoning_efforts:vec!["low".into(),"medium".into(),"high".into()],default_reasoning_effort:Some("medium".into())});
        options.push(choice(&id,&id,description));
    }
    if n==0 { options.push(choice("m-000000000","m-000000000",None)); }
    cfg.session_settings.push(row("model","m-000000000",options));
    cfg.session_settings.push(row("reasoning_effort","effort:medium",vec![choice("_default","Default",None),choice("effort:low","low",None),choice("effort:medium","medium",None),choice("effort:high","high",None)]));
    cfg
}
fn model_value(n:usize)->String {
    if n==0 { return "m-000000000".into(); }
    let hash=Sha256::new().chain_update(("openrouter".len() as u64).to_be_bytes()).chain_update("openrouter").chain_update("m-000000000").finalize();
    format!("route:{hash:x}")
}
fn parity(){
    let mut checks=0;
    for n in [0,1,10,128,1000,4000] {
        let mut c=config(n);let token=model_value(n);
        // Default, ordered/hidden effort and blocked active model controls.
        for p in [Policy::default(),Policy::fixture("openrouter",serde_json::json!({"order":["m-000000000"],"hidden_efforts":{"m-000000000":["low"]}})),Policy::fixture("openrouter",serde_json::json!({"hidden":["m-000000000"]}))] {
            assert_eq!(serde_json::to_vec(&a::bench_settings(&c,&p)).unwrap(),serde_json::to_vec(&b::bench_settings(&c,&p)).unwrap());checks+=1;
            for (id,v) in [("model",token.as_str()),("model","missing"),("reasoning_effort","effort:medium"),("reasoning_effort","effort:low"),("reasoning_effort","_default"),("reasoning_effort","unknown"),("provider-secret","bad")]{
                assert_eq!(a::bench_update(&c,&p,id,v),b::bench_update(&c,&p,id,v));checks+=1;
            }
            c.activity=Some(AppSessionActivity{status:AppSessionActivityStatus::Running,running_runs:1,running_run_ids:vec!["r".into()],pending_approvals:0,pending_user_inputs:0});
            for id in ["model","reasoning_effort","provider-secret"] {assert_eq!(a::bench_update(&c,&p,id,"bad"),Err(Error::Busy));assert_eq!(b::bench_update(&c,&p,id,"bad"),Err(Error::Busy));checks+=1;}
            c.activity=None;
        }
        println!("parity_n={n} config_json_bytes={} settings_json_bytes={}",serde_json::to_vec(&c).unwrap().len(),serde_json::to_vec(&a::bench_settings(&c,&Policy::default())).unwrap().len());
    }
    println!("parity={checks}");
}
fn cpu_ns()->u64 {
    let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
    t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    if args[1]=="parity" {parity();return}
    let variant=args[1].as_str();let mode=args[2].as_str();let n:usize=args[3].parse().unwrap();let repeats:usize=args[4].parse().unwrap();
    let mut c=config(n);let p=Policy::default();let token=model_value(n);
    let update:fn(&ConfigSummary,&Policy,&str,&str)->Result<SessionSettingUpdate,Error>=match variant {"A"=>a::bench_update,"B"=>b::bench_update,_=>panic!("variant")};
    let settings:fn(&ConfigSummary,&Policy)->Vec<Setting>=match variant {"A"=>a::bench_settings,"B"=>b::bench_settings,_=>panic!("variant")};
    if mode=="busy" {c.activity=Some(AppSessionActivity{status:AppSessionActivityStatus::Running,running_runs:1,running_run_ids:vec!["r".into()],pending_approvals:0,pending_user_inputs:0});}
    let input=match mode {"effort"|"busy"=>("reasoning_effort","effort:medium"),"stale"=>("reasoning_effort","_default"),"unknown"=>("provider-secret","bad"),"model"=>("model",token.as_str()),"settings"=>("",""),_=>panic!("mode")};
    let expected=if mode=="settings" {settings(&c,&p).iter().map(|s|s.options.len()).sum::<usize>()} else {match update(&c,&p,input.0,input.1){Ok(_)=>1,Err(Error::Busy)=>2,Err(Error::Stale)=>3,Err(e)=>panic!("{e:?}")}};
    let before_cpu=cpu_ns();let started=Instant::now();let mut result=0;
    if mode=="settings" {
        for _ in 0..repeats {let v=black_box(settings(black_box(&c),black_box(&p)));result+=v.iter().map(|s|s.options.len()).sum::<usize>();drop(black_box(v));}
    } else {
        for _ in 0..repeats {let v=black_box(update(black_box(&c),black_box(&p),black_box(input.0),black_box(input.1)));result+=match &v{Ok(_)=>1,Err(Error::Busy)=>2,Err(Error::Stale)=>3,Err(e)=>panic!("{e:?}")};drop(v);}
    }
    let wall_ns=started.elapsed().as_nanos();let cpu=cpu_ns()-before_cpu;
    assert_eq!(result,expected*repeats);
    println!("variant={variant} mode={mode} n={n} repeats={repeats} wall_ns={wall_ns} cpu_ns={cpu} result={result} expected={expected}");
}
