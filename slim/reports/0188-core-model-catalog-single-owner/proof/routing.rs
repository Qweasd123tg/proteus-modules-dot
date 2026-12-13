use super::*;
use crate::core::{AssemblyExportUse, AssemblyModuleSource, PreparedAssembly};
use crate::domain::ModuleKind;

fn catalogue(id: &str) -> Value {
    json!({"models":[{"id":format!("{id}-model"),"display_name":id,
        "description":null,"hidden":false,"reasoning_efforts":[],"default_reasoning_effort":null}]})
}
fn pid(path: &Path) -> String {
    std::fs::read_to_string(path).unwrap()
}

#[tokio::test]
async fn arch35_active_sibling_and_unaliased_routes_survive_handoff() {
    for active in [true, false] {
        let cwd = tempfile::tempdir().unwrap();
        let first = cwd.path().join("a.pid");
        let second = cwd.path().join("b.pid");
        let third = cwd.path().join("c.pid");
        let worker = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/process_model.py");
        let route = |id: &str, path: &Path| {
            let mut s = settings();
            s["pid_marker"] = json!(path);
            s["catalog"] = catalogue(id);
            if id != "a" || !active {
                s["metadata_errors"] = json!({"describe":"inactive must not be described"});
            }
            s
        };
        let mut cfg:AppConfig=serde_json::from_value(json!({
            "active_provider":"visible","providers":{"visible":{"provider":"a","model":"fixture","stream":true},"other":{"provider":"b","model":"fixture"}},
            "components":{"bundle":{"command":"python3","args":["-B",worker],"exports":{"model":{"a":{},"b":{}}}},
                          "third-package":{"command":"python3","args":["-B",worker],"exports":{"model":{"c":{}}}}},
            "module_config":{"model":{"a":route("a",&first),"b":route("b",&second),"c":route("c",&third)}}
        })).unwrap();
        if !active {
            cfg.active_provider = None;
        }
        let entries = ModuleCatalog::from_config(&cfg).unwrap();
        let ids = entries
            .entry_summaries()
            .into_iter()
            .map(|e| e.id)
            .collect::<Vec<_>>();
        assert_eq!(ids, ["a", "b", "c"]);
        assert_eq!(entries.manifests_by_kind(ModuleKind::Model).len(), 3);
        assert!(!first.exists() && !second.exists() && !third.exists());
        let mut invalid = crate::core::ModelConfig::default();
        invalid.provider = "visible".into();
        let error = entries
            .build_model_adapter(&invalid, cwd.path())
            .err()
            .unwrap();
        assert_eq!(error.to_string(), "unsupported model module: visible");
        let (plan, registry) =
            PreparedAssembly::from_catalog(cfg, cwd.path().into(), None, entries)
                .unwrap()
                .into_parts();
        assert_eq!(plan.model.is_some(), active);
        if active {
            let model = plan.model.as_ref().unwrap();
            assert_eq!(
                (
                    model.profile_id.as_str(),
                    model.provider.as_str(),
                    model.name.as_str(),
                    model.stream
                ),
                ("visible", "a", "fixture", true)
            );
            let slot = plan.slots.iter().find(|s| s.id == "model").unwrap();
            assert_eq!(slot.component_id.as_deref(), Some("bundle"));
            assert_eq!(slot.source, Some(AssemblyModuleSource::Process));
            assert_eq!(
                registry.model_catalog().await.unwrap().unwrap().models[0].id,
                "a-model"
            );
        } else {
            assert!(registry.model_catalog().await.unwrap().is_none());
        }
        for component in &plan.components {
            for e in &component.exports {
                assert_eq!(
                    e.use_state,
                    if active && e.module_id == "a" {
                        AssemblyExportUse::Selected
                    } else {
                        AssemblyExportUse::Available
                    }
                );
            }
        }
        assert_eq!(first.exists(), active);
        assert_eq!(second.exists(), active);
        assert!(!third.exists());
        assert!(
            registry
                .refresh_inactive_model_catalog("visible")
                .await
                .unwrap()
                .is_none()
        );
        assert!(
            registry
                .refresh_inactive_model_catalog("absent")
                .await
                .unwrap()
                .is_none()
        );
        for id in ["b", "a", "c", "b", "c"] {
            if id == "a" && active {
                continue;
            }
            let actual = registry
                .refresh_inactive_model_catalog(id)
                .await
                .unwrap()
                .unwrap();
            assert_eq!(serde_json::to_value(actual).unwrap(), catalogue(id));
            assert_eq!(
                registry.last_shared_model_catalog(id).unwrap().models[0].id,
                format!("{id}-model")
            );
        }
        assert_eq!(pid(&first), pid(&second));
        assert_ne!(pid(&first), pid(&third));
        for mark in [&first, &second, &third] {
            assert_eq!(pid(mark).lines().count(), 1);
        }
        if active {
            assert_eq!(
                registry
                    .interactive_model_catalog()
                    .await
                    .unwrap()
                    .unwrap()
                    .models[0]
                    .id,
                "a-model"
            );
        }
        println!(
            "route owner: active={active} aliases=visible/other routes=a,b,c shared_pid=true isolated_c=true initialized_once=true"
        );
    }
}

#[tokio::test]
async fn arch35_registration_owns_default_timeout_and_binding_not_stream_or_name() {
    let cwd = tempfile::tempdir().unwrap();
    for explicit in [false, true] {
        let mut s = settings();
        let mut req = request("live");
        req.model.model = "from-consumer".into();
        s["expected_input"] = json!({"request":req,"stream":false});
        let d = s.get("descriptor").unwrap().clone();
        s.as_object_mut().unwrap().remove("descriptor");
        s["descriptors"] = json!({"from-consumer":d});
        let mut registered = config("live", s);
        registered.runtime.model_timeout_ms = 0;
        if !explicit {
            let c = registered.components.get_mut("independent").unwrap();
            let mut v = serde_json::to_value(&c).unwrap();
            v["exports"]["model"]["live"] = json!({});
            *c = serde_json::from_value(v).unwrap();
        }
        let catalog = ModuleCatalog::from_config(&registered).unwrap();
        let mut consumer = registered.clone();
        consumer.runtime.model_timeout_ms = 45000;
        let choice = consumer.providers.get_mut("fixture").unwrap();
        choice.stream = false;
        choice.model = "from-consumer".into();
        consumer.module_config.get_mut("model").unwrap().insert("live".to_string(),json!({"metadata_errors":{"describe":"consumer settings must not replace admitted export"}}));
        let cfg = consumer.active_model_config().unwrap();
        let direct = catalog.build_model_adapter(&cfg, cwd.path());
        if explicit {
            let adapter = direct.unwrap();
            assert_eq!(adapter.id(), "independent-model");
            let linked =
                RuntimeRegistry::from_catalog(&consumer, cwd.path().into(), catalog).unwrap();
            assert!(!linked.model_config.unwrap().stream);
            assert_eq!(adapter.complete(req).await.unwrap(), response());
        } else {
            let direct = direct.err().unwrap().to_string();
            assert!(direct.contains("requires timeout_ms"), "{direct}");
            let linked = RuntimeRegistry::from_catalog(&consumer, cwd.path().into(), catalog)
                .err()
                .unwrap();
            assert_eq!(linked.to_string(), direct);
        }
        println!(
            "catalog/config swap: registered default=0 explicit={explicit} consumer default=45000 binding and timeout OK"
        );
    }
}
#[test]
fn arch35_reject_duplicate_export_before_startup() {
    let mut cfg = config("same", settings());
    cfg.components.insert(
        "copy".into(),
        cfg.components.get("independent").unwrap().clone(),
    );
    assert_eq!(
        ModuleCatalog::from_config(&cfg).err().unwrap().to_string(),
        "duplicate process component export: model/same"
    );
}

#[tokio::test]
async fn arch35_second_bootstrap_after_runtime_traffic_is_still_rejected() {
    let cwd = tempfile::tempdir().unwrap();
    let cfg = config("first", settings());
    let catalog = ModuleCatalog::from_config(&cfg).unwrap();
    let adapter = catalog
        .build_model_adapter(&cfg.active_model_config().unwrap(), cwd.path())
        .unwrap();
    assert_eq!(
        adapter.complete(request("first")).await.unwrap(),
        response()
    );
    let e = RuntimeRegistry::from_catalog(&cfg, cwd.path().into(), catalog)
        .err()
        .unwrap();
    assert!(
        format!("{e:#}").contains("bootstrap is closed after runtime traffic starts"),
        "{e:#}"
    );
}
