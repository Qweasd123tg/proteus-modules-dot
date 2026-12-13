use std::{time::Duration,sync::{Arc,Mutex},path::Path};
use serde::{Serialize,Deserialize};
use anyhow::Result;
use crate::contracts::{ModelCatalog,PROCESS_MODEL_CONTRACT_VERSION};
include!("constants.rs");
#[derive(Debug,Default,Clone,Serialize,Deserialize)]
pub struct ProcessComponentConfig;
impl ProcessComponentConfig {
    pub fn exports(&self)->std::iter::Empty<(&str,&str,())>{std::iter::empty()}
}
pub type Trace=Arc<Mutex<Vec<String>>>;
#[derive(Clone)]
pub struct ProcessExportConfig {
    pub name:String,
    pub key:[u8;32],
    pub trace:Trace,
    pub response:std::result::Result<Option<ModelCatalog>,String>,
}
impl ProcessExportConfig {
    pub fn execution_key(&self,_:&Path)->Result<[u8;32]>{
        self.trace.lock().unwrap().push(format!("lookup:{}",self.name));
        Ok(self.key)
    }
    pub fn module_id(&self)->&str {&self.name}
}
struct ProcessExportClient(ProcessExportConfig);
impl ProcessExportClient{
    fn connect(slot:&str,contract:&str,config:ProcessExportConfig,_:&Path,timeout:u64)->Result<Self>{
        assert_eq!(slot,"model");
        assert_eq!(contract,PROCESS_MODEL_CONTRACT_VERSION);
        assert_eq!(timeout,11223);
        config.trace.lock().unwrap().push(format!("connect:{}",config.name));
        Ok(Self(config))
    }
    async fn model_catalog(self,budget:Duration)->Result<Option<ModelCatalog>>{
        let kind=if budget>MODEL_METADATA_BUDGET {"discover"}else{"interactive"};
        self.0.trace.lock().unwrap().push(format!("{}:{}",kind,self.0.name));
        self.0.response.map_err(anyhow::Error::msg)
    }
}
pub mod cache {
    include!("cache.rs");
    pub fn reset(){
        CATALOGS.lock().unwrap().clear();
        CATALOG_ACCESSES.store(1,Ordering::Relaxed);
    }
    pub fn seed(key:[u8;32],age:&str,value:CachedCatalog){
        match age {
            "absent"=>{},
            "file"=>write_snapshot(&snapshot_path(&key).unwrap(),value.as_ref()).unwrap(),
            "fresh"|"stale"|"snapshot"=>{
                let stamp=match age{
                    "fresh"=>Some(Instant::now()),
                    "stale"=>Some(Instant::now()-TTL-Duration::from_secs(1)),
                    _=>None,
                };
                let e=connection_entry(key);
                *e.cached.lock().unwrap()=Some((stamp,value.map(Arc::new)));
            }
            _=>panic!()
        }
    }
    pub fn disk(key:[u8;32])->CachedCatalog{read_snapshot(&snapshot_path(&key).unwrap())}
    pub fn state(key:[u8;32])->String{
        let Some(e)=CATALOGS.lock().unwrap().get(&key).cloned() else {return "absent".into()};
        let kind=if let Some(row)=e.fresh() {
            if row.is_some(){"positive"}else{"negative"}
        } else if e.last().is_some() {"stale"} else if e.cached.lock().unwrap().is_some(){"expired"}else{"blank"};
        format!("{}:{}:{}",kind,e.snapshot_loaded.get().is_some(),e.last_used.load(Ordering::Relaxed))
    }
}
