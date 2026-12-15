from pathlib import Path
import subprocess as sp, json, os, hashlib, sys, tempfile, re, argparse
parser=argparse.ArgumentParser(description="Offline A/B check of compatible catalogs through client projections. Local Git objects only.")
for repo in ("core","desktop","modules","extensions"):
    parser.add_argument("--"+repo, type=Path, required=True)
parser.add_argument("--patch",type=Path,default=Path(__file__).resolve().with_name("v3.patch"))
parser.add_argument("--prepare-only",action="store_true",help="Only reconstruct and hash both source trees, without compiling")
parser.add_argument("--measure",action="store_true",help="Count live requested bytes inside one test-only process, not RSS/PSS")
args=parser.parse_args()
if not args.patch.is_file() or hashlib.sha256(args.patch.read_bytes()).hexdigest()!="f13cc16cd6bbf34f5b1071c4aa6765225354287349ac6dd7dea089aa2e663b33":
    raise SystemExit("Pass --patch PATH to this exact Modules patch")
refs={'core':'2887ed94c6de0b1853da2bfcf113937bfcc73945','desktop':'afd27a07d2e1910354bd951c8930ce8ea29b929f','modules':'f76370ec8c21d2695eb3a46be26ae40d960bb0cd','extensions':'80417ab0cb8dd26dbea1f21d3622b93769138e01'}
files={}
def read(repo,path):
    data=sp.check_output(['git','-C',getattr(args,repo),'show',refs[repo]+':'+path])
    files[repo+'/'+path]=hashlib.sha256(data).hexdigest()
    return data.decode()
def piece(s,start,end):
    return s[s.index(start):s.index(end,s.index(start)+1)]
def core(p):return read('core','crates/proteus-core/src/'+p)
selection=core('app_server/model_selection.rs')
settings=core('app_server/session_settings.rs')
tui=read('core','crates/proteus-tui/src/catalog.rs')
remote=read('desktop','crates/remote/src/protocol.rs')
phone=read('desktop','src/ui/chat/mobile/options.rs')
ext=read('extensions','packages/model/src/settings.rs')
source='''
#![allow(unused_imports, dead_code)]
use std::{collections::{BTreeMap,BTreeSet,HashMap},sync::Arc};
use serde_json::{json, Value};
use anyhow::{Context,Result,bail};
use proteus_core::core::{AppConfig,ProviderProfileConfig};
use proteus_contracts::{app_protocol::{config::{ModelOption,ConfigSummary,ConfigModel}, settings::{SessionSetting,SessionSettingChoice,SessionSettingControl}},contracts::ModelCatalog,domain::{PermissionMode,ModelRef,ReasoningConfig}};
use crate::adapters::{OpenAiResponsesClient,test_http};
use crate::contracts::Model as _;
trait ProfileRead { fn selected_provider_profile(&self)->Result<Option<&ProviderProfileConfig>>; }
impl ProfileRead for AppConfig {
'''+piece(core('core/config.rs'),'    pub(crate) fn selected_provider_profile','    /// Look up an exact').replace('pub(crate) fn','fn')+'''
}
mod preset {
'''+core('core/registry/preset_efforts.rs')+'''
}
'''+piece(selection,'pub(super) struct SelectionSummary','const INACTIVE_CATALOG_LIMIT')+piece(selection,'fn discovered_options','/// Catalogs are grouped')+piece(selection,'pub(super) fn selection_summary','#[cfg(test)]')+piece(settings,'const DEFAULT_EFFORT','#[derive(Debug)]')+piece(settings,'fn choice(','/// Compose every session setting')+'''
mod tui {
use super::*;
'''+piece(tui,'pub struct Model {','pub fn providers(')+'''
}
mod phone {
use super::*;
use serde::Serialize;
use sha2::{Digest,Sha256};
'''+piece(remote,'#[derive(Serialize)]\npub struct Setting {','#[derive(Clone, Serialize)]\npub struct Chat')+piece(phone,'fn route_id(', 'fn update(').replace('fn settings(', 'pub(super) fn settings(')+'''
}
mod extension {
use std::collections::BTreeSet;
'''+read('extensions','sdk/src/value.rs').split('#[cfg(test)]')[0]+piece(ext,"pub struct CatalogEfforts<'a>",'/// A pending switch')+piece(ext,"impl<'a> CatalogEfforts<'a>","\n}\n")+'\n}\n'+piece(ext,'fn step_labels<','/// Only two distinct actions')+'''
pub(super) fn preview(row:&Value) -> Option<(Vec<Value>, Option<usize>)>{ CatalogEfforts(row).preview() }
}
'''+r'''#[derive(Debug)]
struct Sample {
    primary: String,
    primary_code:u16,
    secondary: String,
    secondary_code:u16,
    gateway: bool,
    reasoning: bool,
    populated:bool, missing:bool,
}
fn cases()->Vec<Sample> {
    let manifest = json!({"models":[
        {"slug":"unrelated","supported_reasoning_levels":["never"]},
        {"slug":"x","supported_reasoning_levels":["first"], "default_reasoning_level":"first"},
        {"slug":"x","supported_reasoning_levels":["max",{"effort":" custom "},"max"," \n",{}],"default_reasoning_level":"max","base_instructions":"not forwarded"},
        {"slug":"z","supported_reasoning_levels":["medium"]} ]}).to_string();
    let sample=|data:Value,populated:bool,missing:bool|Sample{
        primary:json!({"data":data}).to_string(),primary_code:200,secondary:manifest.clone(),secondary_code:200,
        gateway:true,reasoning:true,populated,missing};
    let mut items=Vec::new();
    for n in 0..216 {
        let mut row=json!({"id":"x","name":"chosen","display_name":"  ","description":"first","default_reasoning_level":" high ","default_reasoning_effort":" custom "});
        let mut missing=true;
        for (i,k) in ["supported_reasoning_levels","reasoning_efforts","supported_reasoning_efforts"].into_iter().enumerate(){
            let phase=(n/6usize.pow(i as u32))%6;
            if phase>=2 {missing=false;}
            match phase {
                0=>continue,1=>row[k]=Value::Null,
                2=>row[k]=json!([]),3=>row[k]=json!(false),
                4=>row[k]=json!([" high ",{"effort":"named"},"","low","high",null,"ctrl\u{0001}"]),5=>row[k]=json!("not-an-array"),_=>unreachable!()
            }
        }
        items.push(sample(json!([row,{"id":"x"},{"id":"  "},{"id":"z","reasoning_efforts":[]}]),true,missing));
    }
    let bare=||sample(json!([{"id":"x","default_reasoning_level":"wrong","default_reasoning_effort":" custom "},{"id":"z","reasoning_efforts":["low"]}]),true,true);
    for data in [json!([]),json!([{"id":" "}])] {items.push(sample(data,false,false));}
    for (gateway,reasoning) in [(false,false),(true,false),(false,true)] {items.push(Sample{gateway,reasoning,..bare()});}
    for code in [204,404,405,501,403] { items.push(Sample{primary_code:code,..bare()}); }
    for code in [204,404,401,500] {items.push(Sample{secondary_code:code,..bare()});}
    for raw in [r#"{"data":false}"#,r#"{"data":[{"id":"x"},{"id":10}]}"#,r#"{"data":[{"id":"x","id":"dup"}]}"#] {
        items.push(Sample{primary:raw.into(),primary_code:200,populated:false,missing:false,..bare()});
    }
    for raw in [
        r#"{"models":[{"slug":"x","supported_reasoning_levels":["bad"]},{}]}"#,
        r#"{"models":[{"slug":"x","supported_reasoning_levels":["low"]},{"slug":"x"}]}"#,
        r#"{"models":[{"slug":"x","supported_reasoning_levels":["custom","low"]}]}"#,
        r#"{"models":[{"slug":"x","supported_reasoning_levels":["custom","low"],"default_reasoning_level":" bad "}]}"#,
        r#"{"models":[{"slug":"x","supported_reasoning_levels":["custom","low"],"default_reasoning_level":" low "}]}"#,
        r#"{"models":[{"slug":"X","supported_reasoning_levels":["invalid"]}]}"#,
        r#"{"models":[{"slug":" x ","supported_reasoning_levels":["invalid"]}]}"#,
        r#"{"models":[]}"#,
        r#"{"models":false}"#,
        r#"{"models":[{"slug":"x","supported_reasoning_levels":"not-an-array"}]}"#,
    ] { items.push(Sample{secondary:raw.into(),..bare()}); }
    items.push(sample(json!([{"id":"л/\"á"},{"id":"x","name":" x "},{"id":" x "},{"id":"z","name":"привет"}]),true,true));
    items.push(Sample{primary:r#"{"data":[{"id":"\u0078"},{"id":"x","reasoning_efforts":["high"]}]}"#.into(),..bare()});
    items
}

fn project(catalog:Option<ModelCatalog>) -> Value {
    let cfg:AppConfig=serde_json::from_value(json!({"active_provider":"go","providers":{
        "go":{"provider":"pilot","model":"x","reasoning_efforts":["fallback","custom"]},
        "alt":{"provider":"other","model":"x","reasoning_efforts":["other-provider-only"]},
        "z":{"provider":"pilot","model":"z","reasoning_efforts":["zero","special"]}
    }})).unwrap();
    let overlay=preset::PresetEfforts::from_config(&cfg);
    let expanded=catalog.clone().map(|raw|{
        raw.validate().unwrap();
        let untouched=Arc::new(raw.clone());
        let prior=untouched.clone();
        let reference=overlay.apply("pilot", raw.clone());
        let shared=overlay.shared("pilot", untouched);
        assert_eq!(*shared,reference);
        assert_eq!(*prior,raw);
        assert_eq!(Arc::ptr_eq(&prior,&shared),reference==raw);
        assert!(Arc::ptr_eq(&prior,&overlay.shared("foreign",prior.clone())));
        assert!(reference.models.iter().filter(|m|m.id=="x").all(|m| !m.reasoning_efforts.is_empty()&&!m.reasoning_efforts.iter().any(|it|it=="other-provider-only")));
        reference
    });
    let active=Some(ModelRef::new("pilot","x"));
    let mut reasoning=ReasoningConfig::default();
    reasoning.effort=Some("custom".into());
    let summary=selection_summary(&cfg,&active,&reasoning,Ok(expanded.clone()));
    let controls=render(PermissionMode::Normal,&active,&reasoning,&summary);
    let mut config=ConfigSummary{
        model:Some(ConfigModel{provider:"pilot".into(),name:"x".into(),label:"x".into()}),
        model_options:summary.models,session_settings:controls,..Default::default()
    };
    config.reasoning.effort=reasoning.effort;
    config.reasoning.effort_options=summary.efforts;
    let cards:Vec<Value>=tui::models(&config).iter().map(|m|m.card()).collect();
    let previews:Vec<_>=config.model_options.iter().map(|row| extension::preview(&json!(row))).collect();
    let mobile=phone::settings(config.clone());
    assert!(mobile.iter().all(|row|["model","reasoning_effort"].contains(&row.id.as_str())));
    json!({"provider":catalog,"owned_shared":expanded,"config":config,"tui":cards,"extension":previews,"mobile":mobile})
}

#[tokio::test]
async fn clients_agree(){
    use sha2::{Digest,Sha256};
    let data=Arc::new(cases());
    let fixtures=data.clone();
    let server=tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url=format!("http://{}",server.local_addr().unwrap());
    let worker=tokio::spawn(async move{
        let mut counts=vec![(0usize,0usize);fixtures.len()];
        loop {
            let(mut stream,_)=server.accept().await.unwrap();
            let req=test_http::read(&mut stream).await;
            if req.target=="GET /done HTTP/1.1" {
                test_http::reply(&mut stream,200,"application/json","{}").await;
                break;
            }
            let path=req.target.strip_prefix("GET /").unwrap().strip_suffix(" HTTP/1.1").unwrap();
            let (idx,path)=path.split_once('/').unwrap();
            let id:usize=idx.parse().unwrap();
            let sample=&fixtures[id];
            assert_eq!(req.headers["authorization"],"Bearer fixture");
            assert!(!req.headers.contains_key("chatgpt-account-id"));
            assert!(req.body.is_empty());
            let (code,body)=match path {
                "v1/models"=>{counts[id].0+=1;(sample.primary_code,sample.primary.as_str())},
                "v1/models?format=codex"=>{counts[id].1+=1;(sample.secondary_code,sample.secondary.as_str())},
                other=>panic!("unexpected target {other}")
            };
            test_http::reply(&mut stream,code,"application/json",body).await;
        }
        counts
    });
    let mut digest=Sha256::new();
    let (mut ok, mut absent,mut refused)=(0,0,0);
    for (id,sample) in data.iter().enumerate(){
        let client=OpenAiResponsesClient::from_provider_config(json!({
            "implementation":"openai_compatible","base_url":format!("{url}/{id}/v1"),"api_key":"fixture",
            "codex_gateway":sample.gateway,"capabilities":{"supports_reasoning_config":sample.reasoning}
        })).unwrap();
        let projection=match client.catalog().await{
            Ok(value)=>{
                if value.is_some(){ok+=1;} else {absent+=1;}
                project(value)
            }
            Err(e)=>{refused+=1;let detail=format!("{e:#}");assert!(!detail.contains("fixture")&&!detail.contains("not forwarded"));json!({"error":detail})},
        };
        digest.update(serde_json::to_vec(&projection).unwrap());
    }
    reqwest::get(format!("{url}/done")).await.unwrap();
    let counts=worker.await.unwrap();
    let secondary:usize=counts.iter().map(|p|p.1).sum();
    let optimized=std::env::var("P100_AFTER").unwrap()=="1";
    for (id,(count,sample)) in counts.into_iter().zip(data.iter()).enumerate(){
        let eligible=sample.gateway&&sample.reasoning&&sample.populated&&sample.primary_code==200;
        assert_eq!(count,(1,usize::from(eligible&&(!optimized||sample.missing))),"sample {id}");
    }
    println!("clients cases={} ok={} absent={} refused={} primary={} optional={} total={} sha={:x}",data.len(),ok,absent,refused,data.len(),secondary,data.len()+secondary,digest.finalize());
}

'''

from hashlib import sha256

def run(root, *cmd, timeout=3600):
    result=sp.run(cmd, cwd=root, env=env, text=True, stdout=sp.PIPE, timeout=timeout)
    if result.returncode:
        print(result.stdout[-3000:])
        raise SystemExit(result.returncode)
    return result.stdout

if sha256(source.encode()).hexdigest()!="7a527e569984cea8cdcb6ce83eb2b20b9b0194023d32dc0ddd252cda53ec59ad":
    raise SystemExit("Client projection sources or test harness differ")

if args.measure:
    source+=r'''use std::alloc::{GlobalAlloc,System,Layout};
use std::sync::atomic::{AtomicIsize,Ordering::Relaxed};
struct Count;
static LIVE:AtomicIsize=AtomicIsize::new(0);
static PEAK:AtomicIsize=AtomicIsize::new(0);
fn add(n:isize) { let now=LIVE.fetch_add(n,Relaxed)+n; PEAK.fetch_max(now,Relaxed); }
// Standalone, test-only allocation tally; no production changes.
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self, l:Layout)->*mut u8 {
        let p=unsafe{System.alloc(l)}; if !p.is_null(){add(l.size() as isize);} p
    }
    unsafe fn dealloc(&self,p:*mut u8,l:Layout){
        unsafe{System.dealloc(p,l)}; add(-(l.size() as isize));
    }
    unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{
        let p=unsafe{System.alloc_zeroed(l)}; if !p.is_null(){add(l.size() as isize);} p
    }
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {
        let q=unsafe{System.realloc(p,l,n)}; if !q.is_null(){add(n as isize-l.size() as isize);} q
    }
}
#[global_allocator] static COUNT:Count=Count;
#[tokio::test]
async fn retained() {
    for round in 0..3 {
        for (n,scenario) in [(8192,"all-missing"),(8192,"one-missing"),(8192,"complete"),(8192,"disabled"),(4096,"large-desc"),(17,"sparse"),(5000,"all-missing"),(6021,"dup"),(1587,"all-missing"),(4097,"manifest-heavy"),(9001,"default"),(100,"long-id"),(153,"empty-manifest"),(3137,"mixed-missing")]{
            let mut body=String::from("{\"data\":[");
            for i in 0..n {
                if i>0 {body.push(',');}
                let mut item=json!({"id":format!("vendor/{i}"),"name":format!("Label {i}")});
                if (i>0 || scenario=="complete") && scenario!="all-missing" {
                    item["reasoning_efforts"]=json!(["low","high",{"effort":"max"}]);
                }
                if scenario=="long-id" {item=json!({"id":format!("{i}{}","x".repeat(32000))});}
                if scenario=="dup" {item=json!({"id":format!("key/{}",i%3)});}
                if scenario=="default" {item=json!({"id":format!("vendor/{i}"), "default_reasoning_effort":"future"});}
                if scenario=="mixed-missing" && i%3!=0 {item=json!({"id":format!("vendor/{i}")});}
                if scenario=="large-desc" {item["description"]=json!("a".repeat(1024))}
                body.push_str(&item.to_string());
            }
            body.push_str("]}");
            let size=body.len();
            let manifest=match scenario {
                "empty-manifest" => r#"{"models":[]}"#.to_owned(),
                "manifest-heavy" => json!({"models":(0..16384).map(|i|json!({"slug":format!("vendor/{i}"),"supported_reasoning_levels":["alpha","low","xhigh","max"]})).collect::<Vec<_>>()} ).to_string(),
                _=>r#"{"models":[{"slug":"vendor/0","supported_reasoning_levels":["max"]}]}"#.to_owned(),
            };
            let listener=tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
            let url=format!("http://{}",listener.local_addr().unwrap());
            let client=OpenAiResponsesClient::from_provider_config(json!({
               "implementation":"openai_compatible","base_url":format!("{url}/v1"),
               "codex_gateway":true,"capabilities":{"supports_reasoning_config":scenario!="disabled"}
            })).unwrap();
            let task=tokio::spawn(async move{
                let mut before=0; let mut retained=0;
                loop{
                    let(mut stream,_)=listener.accept().await.unwrap();
                    let req=test_http::read(&mut stream).await;
                    match req.target.as_str(){
                        "GET /v1/models HTTP/1.1"=>{
                            before=LIVE.load(Relaxed);
                            test_http::reply(&mut stream,200,"application/json",&body).await;
                        }
                        "GET /v1/models?format=codex HTTP/1.1"=>{
                            retained=LIVE.load(Relaxed)-before;
                            test_http::reply(&mut stream,200,"application/json",&manifest).await;
                        }
                        "GET /done HTTP/1.1"=>{
                            test_http::reply(&mut stream,200,"application/json","{}").await;
                            break;
                        }
                        _=>panic!("unknown request")
                    }
                }
                std::hint::black_box(body);
                retained
            });
            let baseline=LIVE.load(Relaxed); PEAK.store(baseline,Relaxed);
            let result=client.catalog().await.unwrap().unwrap();
            let peak=PEAK.load(Relaxed)-baseline;
            let live=LIVE.load(Relaxed)-baseline;
            assert_eq!(result.models.len(),if scenario=="dup"{3}else{n});
            reqwest::get(format!("{url}/done")).await.unwrap();
            let retained=task.await.unwrap();
            println!("memory {scenario} {round} rows={n} bytes={size} stage={retained} peak={peak} live={live}");
        }
    }
}
'''
with tempfile.TemporaryDirectory(prefix="model-catalog-ab-") as tmp:
    tmp=Path(tmp)
    env=dict(os.environ, CARGO_TARGET_DIR=str(tmp/"target"), CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0",
             CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0", CARGO_BUILD_JOBS="2",
             NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    nproj=0
    for label in ("original","patched"):
        root=tmp/label
        root.mkdir()
        env["P100_AFTER"]="1" if label=="patched" else "0"
        # Only copy pinned files required by the model-pack tests. Leave user trees untouched.
        names=run(args.modules,"git","ls-tree","-r","--name-only",refs["modules"],"--",
                  "model/model-pack","components/model-pack-module/model-connections.json","Cargo.lock").splitlines()
        for path in names:
            dest=root/path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(sp.check_output(["git","-C",args.modules,"show",refs["modules"]+":"+path]))
        if label=="patched":
            run(root,"git","apply","--whitespace=error-all","--check",args.patch.resolve())
            run(root,"git","apply","--whitespace=error-all",args.patch.resolve())
        deps=[line for line in read("modules","Cargo.toml").splitlines()
              if line.startswith(("proteus-core = { git", "proteus-contracts = { git"))]
        if len(deps)!=2: raise SystemExit("Workspace dependency mismatch")
        (root/"Cargo.toml").write_text('[workspace]\nresolver="2"\nmembers=["model/model-pack"]\n[workspace.dependencies]\n'+'\n'.join(deps)+'\n')
        pack=root/"model/model-pack"
        with (pack/"Cargo.toml").open("a") as f: f.write('\nsha2="=0.10.9"\n')
        adapter=pack/"src/adapters"
        with (adapter/"mod.rs").open("a") as f: f.write('\n#[cfg(test)]\nmod cross_probe;\n')
        (adapter/"cross_probe.rs").write_text(source)
        print(label,"api_catalog.rs",sha256((adapter/"openai/api_catalog.rs").read_bytes()).hexdigest(),flush=True)
        if args.prepare_only:
            run(root,"cargo","metadata","--offline","--no-deps","--format-version","1")
            continue
        log=run(root,"cargo","test","--offline","--lib","-p","model-pack","--","api_catalog::tests::","codex_effort_tests::","codex_catalog_tests::","cross_probe::","--test-threads=1","--nocapture")
        entry=re.search(r"clients cases=245 ok=237 absent=4 refused=4 primary=245 optional=(\d+) total=(\d+) sha=([a-f0-9]+)",log)
        if not entry: raise SystemExit(log[-1500:])
        print(entry[0])
        if args.measure:
            observations = re.findall(r"memory [^\n]+",log)
            if len(observations)!=42: raise SystemExit("Expected 14 fixtures x 3 rounds")
            for row in observations: print(label,row)
        if entry.groups()[:2] != (("232","477") if label=="original" else ("24","269")): raise SystemExit("HTTP count mismatch")
        if label=="original": expected=entry[3]
        elif entry[3]!=expected: raise SystemExit("Client projections differ")
        nproj+=1
    if nproj==2: print("PASS: client projections identical; 208 unnecessary optional requests removed in the synthetic matrix")
    else: print("Prepared both inputs only, tests not run")
