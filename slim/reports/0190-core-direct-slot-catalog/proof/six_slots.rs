use super::*;
use crate::contracts::{
    ApprovalPolicy, CancellationToken, ContextBuilder, ExecutionScope, SessionStorageRequest,
    SessionStorageResponse, Workflow,
};
use crate::core::{AssemblyModuleSource, PreparedAssembly};
use crate::domain::{AgentTask, PermissionMode, PolicyDecision, ToolSafety, ToolSpec};
use std::collections::BTreeSet;

fn config_for(cwd: &Path, label: &str) -> AppConfig {
    let dir = Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut s = settings();
    s["generation"] = json!(label);
    serde_json::from_value(json!({
        "active_provider":"selected","providers":{"selected":{"provider":"same","model":"fixture","stream":true}},
        "modules":{"session_storage":"same","workflow":"same","policy":"same","context":"same","hooks":["a","z"]},
        "components":{
            "live":{"command":"python3","args":["-B",dir.join("tests/fixtures/arch37_worker.py"),
                dir.join("../../examples/modules"),cwd.join(label),label],
                "exports":{"model":{"same":{}},"hook":{"a":{},"z":{}},"policy":{"same":{}},
                    "workflow":{"same":{}},"context":{"same":{}},"context_provider":{"same":{}},
                    "session_storage":{"same":{}}}},
            "not-live":{"command":cwd.join("unused-by-design-arch37"),
                "exports":{"model":{"cold":{}},"policy":{"cold":{}},"workflow":{"cold":{}},
                    "hook":{"cold":{}},"context":{"cold":{}},"session_storage":{"cold":{}}}}
        },
        "module_config":{"model":{"same":s}},
        "runtime":{"workflow_timeout_ms":11000,"model_timeout_ms":12000}
    })).unwrap()
}

fn assembled(cwd: &Path, label: &str) -> PreparedAssembly {
    let mut config = config_for(cwd, label);
    let admitted = ModuleCatalog::from_config(&config).unwrap();
    assert!(!cwd.join(label).exists());
    let rows = admitted.entry_summaries();
    assert_eq!(rows.len(), 13);
    assert_eq!(
        rows.iter()
            .map(|e| e.slot.as_str())
            .collect::<BTreeSet<_>>(),
        BTreeSet::from([
            "model",
            "context",
            "workflow",
            "hook",
            "session_storage",
            "policy"
        ])
    );
    assert!(
        rows.windows(2)
            .all(|p| (&p[0].slot, &p[0].id) < (&p[1].slot, &p[1].id))
    );
    for row in &rows {
        assert_eq!(row.manifest.id, row.id);
        assert_eq!(row.manifest.kind.as_str(), row.slot);
        assert_eq!(
            crate::core::catalog_module_source(row),
            AssemblyModuleSource::Process
        );
    }
    config.providers.get_mut("selected").unwrap().stream = false;
    config.runtime.model_timeout_ms = 8100;
    config.runtime.workflow_timeout_ms = if label == "one" { 7100 } else { 0 };
    if label == "one" {
        config.modules.hooks.reverse();
    }
    config
        .module_config
        .get_mut("model")
        .unwrap()
        .insert("same".into(), json!({"generation":"WRONG"}));
    let assembly = PreparedAssembly::from_catalog(config, cwd.to_owned(), None, admitted).unwrap();
    let chosen = assembly.plan().model.as_ref().unwrap();
    assert_eq!(chosen.profile_id, "selected");
    assert_eq!(chosen.provider, "same");
    assert!(!chosen.stream);
    let ids = assembly
        .registry()
        .hooks
        .iter()
        .map(|(k, _)| k.as_str())
        .collect::<Vec<_>>();
    assert_eq!(
        ids,
        if label == "one" {
            ["z", "a"]
        } else {
            ["a", "z"]
        }
    );
    assembly
}
async fn exercise(reg: &RuntimeRegistry, cwd: &Path, label: &str) {
    let scope = ExecutionScope::fresh(CancellationToken::new());
    let ctx = reg
        .workflow_execution_context(
            scope,
            Arc::new(HeadlessApprovalTransport),
            PermissionMode::Normal,
        )
        .unwrap();
    let observed = ctx
        .execution()
        .require_model()
        .unwrap()
        .complete(request("same"))
        .await
        .unwrap();
    assert_eq!(observed.messages.last().unwrap().display_text(), "hello");
    let output = reg
        .workflow
        .run(AgentTask::new("echo", cwd.into()), vec![], ctx)
        .await
        .unwrap();
    assert_eq!(output.output.text, format!("done-{label}"));
    let spec = ToolSpec::new(
        "local_probe",
        "test",
        json!({"type":"object"}),
        ToolSafety::ReadOnly,
    );
    let results = reg
        .policy
        .evaluate_visible_tools(cwd, &[spec])
        .await
        .unwrap();
    assert!(matches!(&results[..],[PolicyDecision::Deny{reason}] if reason==label));
    let storage = reg.session_storage.as_ref().unwrap();
    let reply = storage
        .execute(SessionStorageRequest::List {
            config_root: cwd.into(),
            workspace_path: None,
            audit: false,
        })
        .await
        .unwrap();
    assert!(matches!(reply,SessionStorageResponse::Sessions{sessions} if sessions.is_empty()));
}
#[tokio::test]
async fn two_retained_assemblies_invoke_six_slots_and_nested_provider() {
    let cwd = tempfile::tempdir().unwrap();
    let old = assembled(cwd.path(), "one");
    let new = assembled(cwd.path(), "two");
    for (a, label) in [(&old, "one"), (&new, "two"), (&old, "one")] {
        exercise(a.registry(), cwd.path(), label).await;
    }
    let mut pids = BTreeSet::new();
    for (label, repeats) in [("one", 2usize), ("two", 1)] {
        let trace = std::fs::read_to_string(cwd.path().join(label)).unwrap();
        let rows = trace
            .lines()
            .map(|s| s.split_once(' ').unwrap())
            .collect::<Vec<_>>();
        let workers = rows.iter().map(|x| x.0).collect::<BTreeSet<_>>();
        assert_eq!(workers.len(), 1);
        assert!(pids.insert(rows[0].0.to_string()));
        let events = rows.iter().map(|x| x.1).collect::<Vec<_>>();
        println!("generation={label} one PID {:?}", events);
        assert_eq!(events.iter().filter(|e| **e == "init").count(), 1);
        for op in [
            "model/same/stream",
            "workflow/same/run",
            "context/same/build",
            "context_provider/same/provide",
            "policy/same/evaluate_visibility",
            "session_storage/same/execute",
        ] {
            assert_eq!(events.iter().filter(|e| **e == op).count(), repeats, "{op}");
        }
        let hooks = events
            .iter()
            .filter_map(|event| event.strip_suffix("/hook.invoke/before_model"))
            .collect::<Vec<_>>();
        let expected = if label == "one" {
            ["hook/z", "hook/a"]
        } else {
            ["hook/a", "hook/z"]
        };
        assert_eq!(hooks, expected.repeat(repeats));
    }
    assert_eq!(pids.len(), 2);
}
#[test]
fn three_fixture_overrides_replace_admitted_entries_without_starting_processes() {
    let cwd = tempfile::tempdir().unwrap();
    let cfg: AppConfig = serde_json::from_value(json!({
        "modules":{"context":"m","policy":"m","workflow":"m"},
        "components":{"not-live":{"command":"must-never-run-arch37",
         "exports":{"context":{"m":{}},"workflow":{"m":{}},"policy":{"m":{}}}}}
    }))
    .unwrap();
    let mut catalog = ModuleCatalog::from_config(&cfg).unwrap();
    let context: Arc<dyn ContextBuilder> = Arc::new(crate::stubs::EmptyContextBuilder);
    let workflow: Arc<dyn Workflow> = Arc::new(crate::stubs::NoWorkflow);
    let policy: Arc<dyn ApprovalPolicy> = Arc::new(crate::stubs::DenyAllPolicy);
    catalog.register_test_context("m", context.clone());
    catalog.register_test_workflow("m", Arc::new(crate::stubs::NoWorkflow));
    catalog.register_test_workflow("m", workflow.clone());
    catalog.register_test_policy("m", policy.clone());
    let rows = catalog.entry_summaries();
    assert_eq!(rows.len(), 3);
    assert!(
        rows.iter()
            .all(|r| crate::core::catalog_module_source(r) == AssemblyModuleSource::Builtin)
    );
    let reg = RuntimeRegistry::from_catalog(&cfg, cwd.path().into(), catalog).unwrap();
    assert!(Arc::ptr_eq(&reg.policy, &policy));
    assert!(Arc::ptr_eq(&reg.context, &context));
    assert!(Arc::ptr_eq(&reg.workflow, &workflow));
}
#[test]
fn absent_selected_process_is_an_error_for_every_behavior_slot() {
    let cwd = tempfile::tempdir().unwrap();
    for kind in [
        "model",
        "hook",
        "policy",
        "context",
        "workflow",
        "session_storage",
    ] {
        let mut cfg = config_for(cwd.path(), "unused");
        cfg.components.remove("live");
        cfg.module_config.clear();
        cfg.modules = Default::default();
        cfg.active_provider = None;
        if kind != "model" {
            cfg.providers.clear();
        }
        match kind {
            "model" => {
                cfg.active_provider = Some("selected".into());
                cfg.providers.get_mut("selected").unwrap().provider = "cold".into();
            }
            "hook" => cfg.modules.hooks = vec!["cold".into()],
            "context" => cfg.modules.context = Some("cold".into()),
            "workflow" => cfg.modules.workflow = Some("cold".into()),
            "session_storage" => cfg.modules.session_storage = Some("cold".into()),
            "policy" => cfg.modules.policy = Some("cold".into()),
            _ => unreachable!(),
        }
        let err = PreparedAssembly::from_config(cfg, cwd.path().into(), None)
            .err()
            .expect("must not silently fall back");
        let msg = format!("{err:#}");
        eprintln!("{kind}: {msg}");
        assert!(
            msg.contains("failed to spawn component process") && msg.contains("os error 2"),
            "{kind}: {msg}"
        );
    }
    assert!(!cwd.path().join("unused").exists());
}
