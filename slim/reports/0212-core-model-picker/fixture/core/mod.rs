use std::{collections::BTreeMap, path::{Path,PathBuf}, sync::Arc};
use serde::{Serialize,Deserialize};
use anyhow::{Context,Result,bail};
use crate::domain::{ReasoningConfig,ModelRef,PermissionMode};
use crate::contracts::{ModelCatalog,ToolRegistry,ModelSessionOption};
use crate::process_adapters::{CatalogRead,ProcessExportConfig};
type ModelSourceMetadata = serde_json::Value;
type BehaviorSourceMetadata = serde_json::Value;
type PromptCommandConfig = serde_json::Value;
type InstructionSourceConfig = serde_json::Value;
type ModulesConfig = BTreeMap<String,String>;
type PermissionsConfig = serde_json::Value;
type AppServerConfig = serde_json::Value;
type EventLogConfig = serde_json::Value;
#[derive(Serialize,Deserialize,Default,Debug,Clone)]
pub struct RuntimeConfig {pub model_timeout_ms:u64}
#[derive(Serialize,Deserialize,Default,Debug,Clone)]
pub struct ToolsConfig {pub enabled:Vec<String>}
#[derive(Serialize,Deserialize,Default,Debug,Clone)]
pub struct AgentControlConfig {pub surface:String}
include!("config_fields.rs");
include!("selection_impl.rs");

pub struct SessionStore;
pub mod model_session_options {
    use super::*;
    pub async fn effective(_: &SessionStore,_:&ModelRef,_:&[ModelSessionOption])->Result<Option<BTreeMap<String,String>>> {
        panic!("no session store in picker leaf")
    }
}
pub struct ModelService;
impl ModelService {
    pub async fn catalog(&self)->Result<Option<ModelCatalog>> {panic!("no fallback service configured")}
    pub fn session_options(&self,_:&ModelRef)->Result<Vec<ModelSessionOption>> {panic!("no session store")}
}
pub struct RuntimeRegistry {
    pub tools:ToolRegistry,
    pub cwd:PathBuf,
    pub model_config:Option<ModelConfig>,
    pub model_exports:BTreeMap<String,ProcessExportConfig>,
    pub runtime_config:RuntimeConfig,
    pub model_service:Option<Arc<ModelService>>,
}
include!("registry_impl.rs");

#[derive(Clone,Copy)]
pub struct Epoch;
impl Epoch { pub fn as_u64(self)->u64 {73} }
pub struct Plan {pub config:AppConfig,pub config_files:Vec<PathBuf>}
impl Plan {pub fn config(&self)->&AppConfig {&self.config}}
pub struct Snapshot {pub registry:RuntimeRegistry,pub assembly_plan:Plan,pub epoch:Epoch}
pub struct Runtime {pub snapshot:Arc<Snapshot>,pub active:Option<ModelRef>,pub reasoning:ReasoningConfig}
impl Runtime {
    pub fn session_dir(&self)->Option<&Path>{None}
    pub fn session_store(&self)->Option<&SessionStore>{None}
    pub async fn configuration_view(&self)->(Arc<Snapshot>,Option<ModelRef>,ReasoningConfig,PermissionMode){
        (self.snapshot.clone(),self.active.clone(),self.reasoning.clone(),PermissionMode::Normal)
    }
}
