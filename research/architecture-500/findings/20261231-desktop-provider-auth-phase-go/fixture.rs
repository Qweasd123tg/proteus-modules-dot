// Source-linked ownership capture only: real ConfigBuilderSnapshot and exact
// ProbeInput, no auth process, GPUI, network, config IPC, or model invocation.
use proteus_contracts::app_protocol::config_builder::{ConfigBuilderSnapshot,ConfigBuilderPlugin,ConfigBuilderPluginExport};
use serde_json::{Map,Value};
use std::{hint::black_box,time::Instant};
include!("probe_input.rs");
fn plugin(id:&str,command:&str,exports:&[(&str,&str,bool)])->ConfigBuilderPlugin {
    ConfigBuilderPlugin{id:id.into(),command:command.into(),description:None,icon:None,exports:exports.iter().map(|(slot,id,active)|ConfigBuilderPluginExport{slot:(*slot).into(),id:(*id).into(),active:*active,description:None,config_schema:None}).collect(),tool_packs:Vec::new()}
}
fn snapshot(bytes:usize)->ConfigBuilderSnapshot {
    let mut s=ConfigBuilderSnapshot::default();
    s.module_config.insert("model".into(),[("target".into(),serde_json::json!({"route":"chosen","credentials":"/synthetic/file","extra":[1,2,3]})),("other".into(),serde_json::json!({"route":"other"}))].into());
    if bytes!=0 {s.module_config.insert("hook".into(),[("hook.instructions".into(),serde_json::json!({"text":"x".repeat(bytes),"placement":"append"}))].into());}
    s.plugins=vec![plugin("zero","/synthetic/zero",&[("tool","target",true)]),plugin("first","/synthetic/first",&[("model","target",true),("model","other",true),("model","target",false)]),plugin("last","/synthetic/last",&[("model","target",true)])];
    let wire=serde_json::to_vec(&s).unwrap();assert!(wire.len()<8*1024*1024);
    serde_json::from_slice(&wire).unwrap()
}
#[inline(never)]fn old_capture(s:&ConfigBuilderSnapshot)->ConfigBuilderSnapshot {Some(s).cloned().unwrap()}
#[inline(never)]fn new_capture(s:&ConfigBuilderSnapshot,provider:&str)->ProbeInput {ProbeInput::capture(s,provider)}
fn actual_old_inputs<'a>(s:&'a ConfigBuilderSnapshot,provider:&str)->(Vec<(&'a str,usize)>,Option<&'a Map<String,Value>>) {
    // Only the fields read by the original background probe, in their original order.
    (s.plugins.iter().map(|p|(p.command.as_str(),p.exports.iter().filter(|e|e.slot=="model"&&e.id==provider).count())).collect(),s.module_config.get("model").and_then(|m|m.get(provider)).and_then(Value::as_object))
}
fn parity(){let mut checks=0;
    for bytes in [0,256,4096,1024*1024] {
        let mut s=snapshot(bytes);
        for _ in 0..3 {
            for provider in ["target","other","absent"] {
                let old=old_capture(&s);let new=new_capture(&s,provider);let (commands,config)=actual_old_inputs(&old,provider);
                assert_eq!(new.plugins.iter().map(|p|(p.command.as_str(),p.matching_exports)).collect::<Vec<_>>(),commands);
                assert_eq!(new.config.as_ref(),config);checks+=1;
            }
            if s.module_config["model"].get("target").is_some_and(Value::is_object){s.module_config.get_mut("model").unwrap().insert("target".into(),Value::Null);}
            else{s.module_config.get_mut("model").unwrap().remove("target");}
        }
        println!("parity_size={bytes} config_json_bytes={}",serde_json::to_vec(&s).unwrap().len());
    }
    println!("parity={checks}");
}
fn cpu_ns()->u64 {let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn memory()->(Option<usize>,Option<usize>){
    fn field(path:&str,key:&str)->Option<usize>{std::fs::read_to_string(path).ok()?.lines().find_map(|l|l.strip_prefix(key)?.split_ascii_whitespace().next()?.parse().ok())}
    (field("/proc/self/smaps_rollup","Pss_Anon:"),field("/proc/self/status","VmHWM:"))
}
fn hook_text(s:&ConfigBuilderSnapshot)->Option<&str>{s.module_config.get("hook")?.get("hook.instructions")?.get("text")?.as_str()}
fn main(){let args:Vec<_>=std::env::args().collect();if args[1]=="parity"{parity();return}
    let variant=args[1].as_str();let mode=args[2].as_str();let bytes:usize=args[3].parse().unwrap();let repeats:usize=args[4].parse().unwrap();let s=snapshot(bytes);
    assert!(matches!(variant,"A"|"B"));
    if mode=="memory"{
        assert!(repeats<=8);let base=memory();
        if variant=="A"{
            let owned:Vec<_>=(0..repeats).map(|_|old_capture(black_box(&s))).collect();
            let saved=memory();let text_bytes:usize=owned.iter().filter_map(hook_text).map(str::len).sum();
            let ptrs:std::collections::HashSet<_>=owned.iter().filter_map(hook_text).map(str::as_ptr).collect();
            assert_eq!(text_bytes,bytes*repeats);if bytes!=0{assert_eq!(ptrs.len(),repeats);assert!(!ptrs.contains(&hook_text(&s).unwrap().as_ptr()));}
            println!("variant={variant} mode={mode} bytes={bytes} copies={repeats} unrelated_owned_bytes={text_bytes} base={base:?} retained={saved:?}");drop(black_box(owned));
        }else{
            let owned:Vec<_>=(0..repeats).map(|_|new_capture(black_box(&s),"target")).collect();let saved=memory();
            assert!(owned.iter().all(|p|p.config.as_ref().is_some_and(|c|c.get("route")==Some(&Value::String("chosen".into())))&&p.plugins.len()==3));
            println!("variant={variant} mode={mode} bytes={bytes} copies={repeats} unrelated_owned_bytes=0 base={base:?} retained={saved:?}");drop(black_box(owned));
        }
        black_box(&s);return
    }
    assert_eq!(mode,"time");let cpu=cpu_ns();let start=Instant::now();
    if variant=="A"{for _ in 0..repeats{drop(black_box(old_capture(black_box(&s))));}}
    else{for _ in 0..repeats{drop(black_box(new_capture(black_box(&s),black_box("target"))));}}
    let wall=start.elapsed().as_nanos();let cpu=cpu_ns()-cpu;
    println!("variant={variant} mode={mode} bytes={bytes} repeats={repeats} wall_ns={wall} cpu_ns={cpu}");
}
