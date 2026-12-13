//! Differential probe; this code is outside the product patch.
use std::{collections::BTreeMap, path::PathBuf, sync::Arc};
use crate::{app_server::AppServerHandle, core::*, contracts::{ModelCatalog,ModelCatalogEntry,ToolRegistry}, domain::{ModelRef,ReasoningConfig}, process_adapters::{cache,Trace,ProcessExportConfig}};
use serde_json::json;

const PROFILES:[&str;3]=["codex","fake","open"];
const ROUTES:[&str;4]=["codex","fake","open","outsider"];
const ACTIVE:[Option<(&str,&str)>;6]=[None,Some(("open","shared")),Some(("open","live-only")),Some(("fake","local")),Some(("codex","shared")),Some(("outsider","visitor"))];
const STATES:[&str;8]=["missing","fresh-","stale-","fresh0","stale0","fresh+","stale+","snapshot+"];
fn key(route:&str, batch:u8)->[u8;32] {
    let mut k=[0u8;32]; k[0]=batch;
    k[1..route.len()+1].copy_from_slice(route.as_bytes()); k
}
fn catalog(route:&str,mark:&str)->ModelCatalog{
    let choice=|name:&str,hidden| ModelCatalogEntry{
        id:name.into(), display_name:format!("{route}/{mark}:{name}"),
        description:Some(format!("catalogue {route} {mark}")), hidden,
        reasoning_efforts:vec!["high".into(),"_default".into()],default_reasoning_effort:Some("high".into())
    };
    let result=ModelCatalog{models:vec![choice("second",false),choice("shared",true),choice("first",false)]};
    result.validate().unwrap(); result
}
fn blank()->ModelCatalog{ModelCatalog{models:vec![]}}
fn seed(route:&str,v:&str){
    let value=match v.chars().last().unwrap(){'-'=>None,'0'=>Some(blank()),'+'=>Some(catalog(route,"memory")),_=>return};
    cache::seed(key(route,0),&v[..v.len()-1],value);
}
fn server(alias:Option<&str>,active:Option<(&str,&str)>,effort:Option<&str>,batch:u8,response:&str)->(AppServerHandle,Trace){
    let config:AppConfig=serde_json::from_value(json!({
        "active_provider":alias,
        "providers":{
            "a":{"provider":"open","model":"alternate","reasoning_efforts":["none"," low ",""]},
            "b":{"provider":"codex","model":"shared","reasoning_efforts":[" codex ","low"]},
            "c":{"provider":"open","model":"shared","reasoning_efforts":["low",""," none "],"reasoning":{"effort":" mid "}},
            "d":{"provider":"fake","model":"local","reasoning_efforts":["auto"]},
            "e":{"provider":"open","model":"shared","reasoning_efforts":["low","high"]},
            "z":{"provider":"open","model":"shared","reasoning_efforts":["max","none"],"stream":false},
            "\u{3000}":{"provider":"open","model":"last","reasoning_efforts":["blank"]} }
    })).unwrap();
    let trace=Trace::default();
    let mut exports=BTreeMap::new();
    for route in ROUTES {
        let response=match response{
            "none"=>Ok(None),
            "empty"=>Ok(Some(blank())),
            "new"=>Ok(Some(catalog(route,"new"))),
            "error"=>Err(format!("unavailable {route}")),
            _=>panic!()
        };
        exports.insert(route.to_owned(),ProcessExportConfig{name:route.into(),key:key(route,batch),trace:trace.clone(),response});
    }
    let handle=AppServerHandle {
        cwd:PathBuf::from("fixture/workspace"), config_path:None,
        runtime:Runtime{
            active:active.map(|(p,m)|ModelRef::new(p,m)),
            reasoning:ReasoningConfig::new(effort.map(str::to_owned),false),
            snapshot:Arc::new(Snapshot{
                epoch:Epoch,assembly_plan:Plan{config,config_files:vec!["fixture/provider.toml".into()]},
                registry:RuntimeRegistry{
                    tools:ToolRegistry::default(),cwd:PathBuf::from("fixture/workspace"),
                    model_config:active.map(|(p,m)|ModelConfig{provider:p.into(),model:m.into(),..Default::default()}),
                    model_exports:exports,model_service:None,runtime_config:RuntimeConfig{model_timeout_ms:11223},
                }
            })
        }
    };
    (handle,trace)
}
fn push_lookups(expected:&mut Vec<String>,active:Option<&str>,preload:bool) {
    for id in ROUTES {
        let ok=if preload {PROFILES.contains(&id)||Some(id)==active} else {PROFILES.contains(&id)&&Some(id)!=active};
        if ok {expected.push(format!("lookup:{id}"))}
    }
}
fn expected_local(scope:&str,active:Option<&str>)->Vec<String>{
    let mut calls=Vec::new();
    if scope=="local"{push_lookups(&mut calls,active,true);}
    push_lookups(&mut calls,active,false);
    if let Some(r)=active {calls.push(format!("lookup:{r}"))}
    calls
}
fn states(batch:u8)->Vec<String>{ ROUTES.iter().map(|r|cache::state(key(r,batch))).collect() }
async fn local_matrix() {
    let mut id=0;
    for alias in [None,Some("z"),Some("a"),Some("b"),Some("missing"),Some(" "),Some("\u{3000}")] {
        for active in ACTIVE {
            let route=active.map(|(p,_)|p);
            for effort in [None,Some(" live "),Some("none")] {
                for (i,state) in STATES.into_iter().enumerate() {
                    for scope in ["local","cached"] {
                        cache::reset();
                        let (server,trace)=server(alias,active,effort,0,"error");
                        for (pos,p) in PROFILES.into_iter().enumerate(){
                            if Some(p)!=route {seed(p,STATES[(i+pos+2)%8]);}
                        }
                        if let Some(p)=route {seed(p,state);}
                        let (s,pending)=server.resolve(scope).await;
                        let calls=trace.lock().unwrap().clone();
                        assert_eq!(calls,expected_local(scope,route));
                        assert_eq!(pending,active.is_some() && matches!(state,"missing"|"stale-"));
                        assert!(s.model_catalog_error.is_none());
                        let rows=s.model_options.iter().filter(|r|Some(r.provider.as_str())==route).collect::<Vec<_>>();
                        if let Some((provider,model))=active {
                            match state {
                                "fresh0"|"stale0"=>assert!(rows.is_empty() && s.reasoning.effort_options.is_empty()),
                                "fresh+"|"stale+"|"snapshot+"=>{
                                    assert_eq!(rows.iter().map(|r|r.name.as_str()).collect::<Vec<_>>(),["second","shared","first"]);
                                    assert!(rows[1].hidden);assert_eq!(rows[0].label,format!("{provider}/memory:second"));
                                    assert_eq!(s.reasoning.effort_options.len(),if model=="shared"{2}else{0});
                                }
                                _=>{
                                    assert!(rows.iter().any(|r|r.name==model));
                                    assert!(s.reasoning.effort_options.iter().any(|v|v=="none"));
                                    assert_eq!(rows.iter().filter(|r|r.name==model).count(),1);
                                    if provider=="open" && model=="shared" && alias==Some("z") && effort==Some(" live "){
                                        assert_eq!(s.reasoning.effort_options,["max","none","low","mid","high","live"]);
                                        assert_eq!(rows.iter().map(|r| r.name.as_str()).collect::<Vec<_>>(),["shared","alternate","last"]);
                                    }
                                    if provider=="open" && model=="live-only" && alias==Some("\u{3000}") && effort.is_none(){
                                        assert_eq!(s.reasoning.effort_options,["none","blank"]);
                                        assert_eq!(rows.iter().map(|r|r.name.as_str()).collect::<Vec<_>>(),["live-only","alternate","shared","last"]);
                                    }
                                }
                            }
                        } else {assert!(s.model.is_none() && s.reasoning.effort_options.is_empty());}
                        println!("{}",json!([scope,id,alias,active,effort,state,pending,calls,states(0),s]));
                        id+=1;
                    }
                }
            }
        }
    }
    assert_eq!(id,2016);
}
async fn live_matrix(){
    let mut id=0;
    for active in ACTIVE {
        let route=active.map(|(p,_)|p);
        for state in STATES {
            for response in ["none","new","empty","error"] {
                for scope in ["active","all"] {
                    cache::reset();
                    let (server,trace)=server(Some("z"),active,Some("auto"),0,response);
                    for p in PROFILES {if Some(p)!=route {seed(p,"fresh+");}}
                    if let Some(p)=route{seed(p,state);}
                    let (s,pending)=server.resolve(scope).await;
                    assert!(!pending);
                    let mut calls=trace.lock().unwrap().clone();
                    let mut want=Vec::new();
                    let fetch=active.is_some()&&!state.starts_with("fresh");
                    let error=fetch&&response=="error";
                    if let Some(p)=route {
                        want.push(format!("lookup:{p}"));
                        if fetch {
                            want.push(format!("connect:{p}"));
                            want.push(format!("discover:{p}"));
                            if error {want.push(format!("lookup:{p}"));}
                        }
                    }
                    push_lookups(&mut want,route,false);
                    let mut cache_order=states(0);
                    if scope=="all"{
                        // The two join! arms may interleave. Keep the order
                        // inside each independent arm, not across the arms.
                        let mut active_calls=vec![];let mut inactive_calls=vec![];
                        for call in calls.iter(){
                            if call.split_once(':').map(|(_,p)|p)==route {active_calls.push(call.clone())}else{inactive_calls.push(call.clone())}
                        }
                        active_calls.extend(inactive_calls);calls=active_calls;
                        for stamp in &mut cache_order {if let Some((s,_))=stamp.rsplit_once(':'){*stamp=s.to_owned();}}
                    }
                    assert_eq!(calls,want);
                    let has_error=error && matches!(state,"missing"|"stale-");
                    assert_eq!(s.model_catalog_error.is_some(),has_error);
                    let labels=s.model_options.iter().filter(|o| Some(o.provider.as_str())==route).map(|o|o.label.as_str()).collect::<Vec<_>>();
                    if has_error || state=="fresh0" || (fetch && response=="empty") || (error&&state=="stale0"){assert!(labels.is_empty());}
                    if fetch && response=="new"{assert_eq!(labels.len(),3);assert!(labels[0].contains("/new:"));}
                    if active.is_none(){assert!(labels.is_empty());}
                    if (active.is_some()&&state=="fresh+") || (error&&matches!(state,"stale+"|"snapshot+")){assert_eq!(labels.len(),3);assert!(labels[0].contains("/memory:"));}
                    println!("{}",json!([scope,id,active,state,response,pending,calls,cache_order,s]));
                    id+=1;
                }
            }
        }
    }
    assert_eq!(id,384);
}
async fn disk_probe(){
    let k=key("open",1);let b=key("codex",1);
    let old=catalog("open","disk");let new=catalog("open","new");
    let mut step=0;
    cache::reset();
    cache::seed(k,"file",Some(old.clone()));
    cache::seed(b,"file",Some(catalog("codex","disk")));
    for (reset,scope,response,expect,pending,ondisk) in [
       (false,"cached","error","fallback",true,"old"),
       (false,"local","error","disk",false,"old"),
       (false,"active","new","new",false,"new"),
       (false,"cached","error","new",false,"new"),
       (true,"cached","error","fallback",true,"new"),
       (false,"local","error","new",false,"new"),
       (false,"active","error","new",false,"new"),
       (false,"active","none","fallback",false,"none"),
       (false,"cached","error","fallback",false,"none"),
       (true,"local","error","fallback",true,"none"),
       (false,"active","empty","empty",false,"empty"),
       (true,"local","error","empty",false,"empty"),
    ] {
        if reset {cache::reset();}
        let (server,trace)=server(Some("z"),Some(("open","shared")),Some("low"),1,response);
        let (s,actual_pending)=server.resolve(scope).await;
        let calls=trace.lock().unwrap().clone();
        let route=Some("open");
        let mut expected=Vec::new();
        if scope=="active" {
            expected.extend(["lookup:open","connect:open","discover:open"].map(str::to_owned));
            if response=="error" {expected.push("lookup:open".into());}
            push_lookups(&mut expected,route,false);
        } else {expected=expected_local(scope,route);}
        assert_eq!(calls,expected);
        assert_eq!(pending,actual_pending);
        let rows=s.model_options.iter().filter(|r|r.provider=="open").collect::<Vec<_>>();
        assert!(s.model_catalog_error.is_none());
        match expect{
            "disk"|"new"=>assert_eq!(rows[0].label,format!("open/{expect}:second")),
            "fallback"=>assert_eq!(rows[0].label,"shared"),
            "empty"=>assert!(rows.is_empty()),
            _=>panic!()
        }
        let disk=cache::disk(k);
        assert_eq!(disk,match ondisk{"old"=>Some(old.clone()),"new"=>Some(new.clone()),"none"=>None,"empty"=>Some(blank()),_=>panic!()});
        println!("{}",json!(["disk",step,scope,response,actual_pending,calls,states(1),disk,s]));
        step+=1;
    }
    assert_eq!(step,12);
}

pub async fn run(){
    local_matrix().await;
    live_matrix().await;
    disk_probe().await;
}
