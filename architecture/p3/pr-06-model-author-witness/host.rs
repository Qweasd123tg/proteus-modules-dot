use anyhow::{Result, ensure};
use proteus_contracts::{contracts::ModelCatalog, domain::ModelRef};
use proteus_core::core::{AppConfig, ModuleCatalog};
use serde_json::{Value, json};
use std::path::Path;
fn config(worker: &Path, trace: &Path, mode: &str) -> Value {
    json!({"active_provider":"fixture","providers":{"fixture":{"provider":"demo","model":"first","stream":true}},
     "components":{"external":{"command":worker,"args":[trace],"exports":{"model":{"demo":{"timeout_ms":3000}}}}},
     "module_config":{"model":{"demo":{"mode":mode}}}})
}
fn bind(
    value: Value,
    cwd: &Path,
) -> Result<std::sync::Arc<dyn proteus_contracts::contracts::Model>> {
    let cfg: AppConfig = serde_json::from_value(value)?;
    ModuleCatalog::from_config(&cfg)?.build_model_adapter(&cfg.active_model_config()?, cwd)
}
fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    ensure!(
        args.len() == 2,
        "expected absolute worker and new empty scratch directory"
    );
    let worker = Path::new(&args[0]).canonicalize()?;
    let cwd = Path::new(&args[1]).canonicalize()?;
    ensure!(
        std::fs::read_dir(&cwd)?.next().is_none(),
        "use an empty dedicated test directory"
    );
    let rt = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()?;
    rt.block_on(async {
 for mode in ["catalog","absent","null","bad-manifest","bad-config-version"]{
  let trace=cwd.join(mode);let mut value=config(&worker,&trace,mode);
  if mode=="bad-config-version"{
   value["components"]["external"]["exports"]["model"]["demo"]["contract_version"]=json!("v0");
   let e=bind(value,&cwd).err().ok_or_else(||anyhow::anyhow!("unexpected override acceptance"))?;
   ensure!(format!("{e:#}").contains("unknown field") && !trace.exists(),"unknown launch key reached worker: {e:#}");
   println!("{}","unsupported host override: rejected before process start");continue;
  }
  let adapter=bind(value,&cwd);
  if mode=="bad-manifest"{
   ensure!(adapter.is_err() && std::fs::read_to_string(&trace)?=="process-started\nfactory\n","wrong manifest not rejected at handshake");
   println!("{}","incorrect worker contract: process launched, no describe");continue;
  }
  let adapter=adapter?;ensure!(adapter.id()=="rust-fixture","bad describe result");
  let initial=ModelRef::new("demo","first");
  let alt=ModelRef::new("demo","second");
  ensure!(adapter.capabilities(&initial)?.max_input_tokens==Some(128),"bad active model");
  let catalog=adapter.catalog().await?;
  let expected=["first","second"].map(|id|json!({"id":id,"display_name":id,"description":null,"hidden":id=="second","reasoning_efforts":["low"],"default_reasoning_effort":"low"}));
  let want=if mode=="catalog"{Some(serde_json::from_value::<ModelCatalog>(json!({"models":expected}))?)}else{None};
  ensure!(catalog==want,"bad catalog result for {mode}");
  ensure!(adapter.capabilities(&alt)?.max_input_tokens==Some(512),"bad second model capabilities");
  ensure!(adapter.capabilities(&alt)?.max_input_tokens==Some(512),"bad cached capabilities");
  let calls=std::fs::read_to_string(&trace)?;
  let expected=if mode=="absent"{"process-started\nfactory\ndescribe\ndescribe\n"}else{"process-started\nfactory\ndescribe\ncatalog\ndescribe\n"};
  ensure!(calls==expected,"unexpected {mode} calls: {calls:?}");
  println!("{mode}: {:?}",calls.lines().collect::<Vec<_>>());
 }
 Ok::<_,anyhow::Error>(())})
}
