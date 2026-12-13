//! A/B driver. Inject the unmodified production functions at the marked locations.
#![allow(dead_code, unused_imports)]
use anyhow::{Context, Result, bail, ensure};
use proteus_contracts::{
    contracts::{self, ModelCatalog},
    domain::{self, ConfiguredMcpServerConfig, ModelRef, PermissionMode, ReasoningConfig},
    model_standard::{InstructionKind, ModelCapabilities},
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{
    cell::RefCell,
    collections::BTreeMap,
    future::Future,
    io::{self, BufRead},
    path::{Path, PathBuf},
    sync::Arc,
    task::{Context as TaskContext, Poll, Waker},
};

mod process_adapters {
    pub type ProcessComponentConfig = serde_json::Value;
}
type BehaviorSourceMetadata = Value;
type PromptCommandConfig = Value;

// This hidden field is skipped by serde. Count full AppConfig clones at its clone boundary.
#[derive(Default, Debug)]
struct ModelSourceMetadata;
impl Clone for ModelSourceMetadata {
    fn clone(&self) -> Self {
        event("clone");
        Self
    }
}
// @PROFILE@
#[derive(Default)]
struct Trace {
    world: Value,
    events: Vec<String>,
    baseline: Value,
    effective: Value,
    hidden_tools: Option<Vec<String>>,
}
thread_local!(static TRACE: RefCell<Trace> = RefCell::new(Trace::default()));
fn event(name: &str) {
    TRACE.with_borrow_mut(|trace| trace.events.push(name.to_owned()));
}
fn world() -> Value {
    TRACE.with_borrow(|t| t.world.clone())
}
struct AppServerHandle {
    cwd: PathBuf,
    config_path: Option<PathBuf>,
}
struct PreparedAssembly(RuntimeRegistry);
impl PreparedAssembly {
    fn registry(&self) -> &RuntimeRegistry {
        &self.0
    }
}
struct RuntimeRegistry {
    model: ModelConfig,
    observed: Option<Arc<ModelCatalog>>,
}
impl RuntimeRegistry {
    fn last_shared_model_catalog(&self, provider: &str) -> Option<Arc<ModelCatalog>> {
        assert_eq!(self.model.provider, provider);
        event("last");
        self.observed.clone()
    }
    fn cached_model_catalog(&self, provider: &str) -> Option<Option<Arc<ModelCatalog>>> {
        assert_eq!(self.model.provider, provider);
        event("cached");
        Some(self.observed.clone())
    }
    async fn model_catalog(&self) -> Result<Option<ModelCatalog>> {
        event("refresh");
        ensure!(world()["fail"] != "refresh", "fixture refresh refused");
        Ok(self.observed.as_deref().cloned())
    }
    async fn interactive_model_catalog(&self) -> Result<Option<ModelCatalog>> {
        event("interactive");
        ensure!(world()["fail"] != "interactive", "fixture interactive refused");
        Ok(self.observed.as_deref().cloned())
    }
    fn model_capabilities(&self, model: &ModelRef) -> Result<Option<ModelCapabilities>> {
        event("capabilities");
        assert_eq!(self.model.model_ref(), *model);
        ensure!(world()["fail"] != "capabilities", "fixture descriptor refused");
        Ok(Some(ModelCapabilities::empty().with_reasoning_config(world()["fail"] != "reason")))
    }
    // @CHOICE@
}
async fn prepare_assembly(
    config: Arc<AppConfig>,
    cwd: &Path,
    config_path: Option<&Path>,
) -> Result<PreparedAssembly> {
    assert_eq!(cwd, Path::new("fixture-workspace"));
    assert_eq!(config_path, Some(Path::new("fixture-profile")));
    event("assembly");
    TRACE.with_borrow_mut(|t| {
        t.effective = serde_json::to_value(config.as_ref()).unwrap();
        t.hidden_tools = config.behavior_tools.clone();
    });
    let model = config.active_model_config()?;
    assert_eq!(serde_json::to_value(&model)?, serde_json::to_value(&config.agent_control.model_defaults)?);
    ensure!(world()["fail"] != "assembly", "fixture assembly refused");
    let catalog: Option<ModelCatalog> = serde_json::from_value(world()["catalog"].clone())?;
    if let Some(catalog) = &catalog {
        catalog.validate().map_err(anyhow::Error::msg)?;
    }
    Ok(PreparedAssembly(RuntimeRegistry {
        model,
        observed: catalog.map(Arc::new),
    }))
}
mod session_behavior {
    use super::*;
    // @OVERLAY@
}
mod session_model {
    use super::*;
    // @ADMISSION@
    pub(super) async fn one(v: &Value) -> Result<Value> {
        let cfg: AppConfig = serde_json::from_value(v["cfg"].clone()).context("profile shape")?;
        let original = serde_json::to_value(&cfg)?;
        TRACE.with_borrow_mut(|t| t.baseline = original.clone());
        let selected: Configuration = serde_json::from_value(v["request"].clone()).context("request shape")?;
        let admission = match v["mode"].as_str().unwrap() {
            "restore" | "saved" => Admission::Restore,
            "exact" => Admission::Exact,
            "picker" => Admission::Picker,
            _ => unreachable!(),
        };
        let server = AppServerHandle {cwd: "fixture-workspace".into(),config_path: Some("fixture-profile".into())};
        let behavior: Option<session_behavior::Selection> = serde_json::from_value(v["overlay"].clone())?;
        let preferred = v.get("preferred").map(|v| serde_json::from_value::<Option<String>>(v.clone())).transpose()?;
        let outcome = if v["mode"] == "saved" {
            prepare_saved(&server, &cfg, &selected).await.map(|_| Value::Null)
        } else {
            prepare_with_admission(&server, &cfg, behavior.as_ref(), &selected, admission, preferred.as_ref())
                .await.map(|(_, selected)| serde_json::to_value(selected).unwrap())
        };
        assert_eq!(original, serde_json::to_value(&cfg)?);
        assert_eq!(cfg.behavior_tools, None);
        outcome
    }
}
fn main() {
    for line in io::stdin().lock().lines() {
        let v: Value = serde_json::from_str(&line.unwrap()).unwrap();
        TRACE.with_borrow_mut(|t| *t = Trace {world: v.clone(), ..Trace::default()});
        let mut future = Box::pin(session_model::one(&v));
        let Poll::Ready(outcome) = future.as_mut().poll(&mut TaskContext::from_waker(Waker::noop())) else {
            panic!("unexpected external work");
        };
        let result = match outcome {
            Ok(value) => json!({"ok": value}),
            Err(err) => json!({"err": format!("{err:#}")}),
        };
        TRACE.with_borrow(|t| println!("{}", json!([t.events,t.baseline,t.effective,t.hidden_tools,result])));
    }
}

