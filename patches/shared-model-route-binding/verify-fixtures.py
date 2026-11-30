from pathlib import Path

setup = r'''
    let config = AppConfig::default();
    let mut routed = config.clone();
    routed.module_config.entry("model".into()).or_default().insert(
        "fake".into(), serde_json::json!({"scope":"inert-memory-fixture","revision":1})
    );
    routed.module_config.get_mut("model").unwrap().insert(
        "other".into(), serde_json::json!({"scope":"other"})
    );
    for (key, provider) in [("z", "fake"), ("a", "fake"), ("other", "other")] {
        routed.components.insert(key.into(), serde_json::from_value(serde_json::json!({
            "command": format!("unused-{key}"),
            "args":["fixture"], "exports":{"model":{(provider):{}}}
        })).unwrap());
    }
    let mut decorated = routed.clone();
    decorated.components.get_mut("a").unwrap().set_icon("assets/test.svg".into());
    let mut changed = decorated.clone();
    changed.module_config.get_mut("model").unwrap().get_mut("fake").unwrap()["revision"] =
        serde_json::json!(2);
    let mut unselected = changed.clone();
    unselected.active_provider = None;
    let cases = [config, routed, decorated, changed, unselected];
'''
for check in ("session_model", "session_selection"):
    body = r'''
    for (i, config) in cases.iter().enumerate() {
        for provider in ["fake", "other", "missing"] {
            let model = ModelRef::new(provider, "synthetic");
            println!("ROUTE_PROBE scoped {i} {provider} {}", binding(config, &model).unwrap());
        }
    }
''' if check == "session_model" else r'''
    let path = std::path::PathBuf::from(std::env::var_os("ROUTE_PROBE_PATH").unwrap());
    for (i, config) in cases.iter().enumerate() {
        println!("ROUTE_PROBE profile {i} {:?}", binding(config, &path).unwrap());
    }
'''
    for side in ("before", "after"):
        p = Path(side)/"crates/proteus-core/src/app_server"/check/"tests.rs"
        with p.open("a") as f:
            f.write("\n#[test]\nfn route_binding_compatibility_probe() {\n"+setup+body+"}\n")
