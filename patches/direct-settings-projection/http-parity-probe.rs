// Insert after `let snapshot: Value = ...` in
// route_config_builder_returns_editable_module_slots in app_server/http/tests/config.rs.
    let canonical = serde_json::to_string(&snapshot).unwrap()
        .replace(config_dir.path().to_str().unwrap(), "/fixture/config")
        .replace(env!("CARGO_MANIFEST_DIR"), "/fixture/core");
    println!("settings-wire {canonical}");
