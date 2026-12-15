// Append to app_server/config_builder/tests.rs only in a disposable checkout.
// Synthetic profile saves, no registered hooks or model turns.
#[tokio::test]
async fn arch150_json_roundtrip() {
    use serde_json::json;
    use std::io::Write;
    let mut trace = std::io::BufWriter::new(
        std::fs::File::create(std::env::var_os("ARCH150_TRACE").unwrap()).unwrap(),
    );
    fn events(c: &AppConfig) -> Value {
        serde_json::to_value(&c.modules.hook_events).unwrap()
    }
    fn write(path: &Path, body: &Value) {
        let text = if path.extension().unwrap() == "toml" {
            toml::to_string_pretty(body).unwrap()
        } else {
            serde_json::to_string_pretty(body).unwrap()
        };
        std::fs::write(path, text).unwrap();
    }
    fn read(path: &Path) -> Value {
        serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap()
    }
    let maps = [
        Value::Null,
        json!({}),
        json!({"mine.id":[]}),
        json!({"shared":[]}),
        json!({"shared":["before_stop","before_model","before_stop"],"α β":[]}),
        json!({"topic / 1":["before_context"],"雪.雪":["turn_settled"],"a\"b":[]}),
        json!({"shared":["before_context"],"parent":["before_stop"],"old":[]}),
    ];
    for route in [
        "single",
        "multi",
        "chain",
        "toml",
        "directory",
        "alias",
        "plain",
        "empty",
        "role",
    ] {
        for (i, local) in maps.iter().enumerate() {
            let home = tempfile::tempdir().unwrap();
            let root = home.path();
            let source = root.join("profile.json");
            let original = root.join("original.json");
            let mut path = source.clone();
            let mut oracle = original.clone();
            let mut wrapper = json!({"runtime":{"model_timeout_ms":98765}});
            if !local.is_null() {
                wrapper["modules"] = json!({"hook_events":local});
            }
            let parent_name = match route {
                "toml" => "base.toml",
                "directory" => {
                    std::fs::create_dir(root.join("inputs")).unwrap();
                    "inputs/base.json"
                }
                _ => "base.json",
            };
            let parent = root.join(parent_name);
            let old = json!({"parent":["before_stop"],"shared":["before_context"],"old":[]});
            let next = json!({"parent":["before_context"],"shared":["before_model"],"fresh":["before_stop"]});
            write(&parent, &json!({"modules":{"hook_events":old}}));
            match route {
                "plain" => {}
                "empty" => wrapper["include"] = json!([]),
                "role" => {
                    wrapper = json!({"include":parent_name,"agent_control":{"roles":[
                        {"name":"editor","description":"editor","config":wrapper},
                        {"name":"other","description":"other","config":{"runtime":{"model_timeout_ms":65432}}}
                    ]}});
                    path = crate::core::config_reference(&source, "editor").unwrap();
                    oracle = crate::core::config_reference(&original, "editor").unwrap();
                }
                "multi" => {
                    write(
                        &root.join("first.json"),
                        &json!({"modules":{"hook_events":{"shared":[],"first":[]}}}),
                    );
                    wrapper["include"] = json!(["first.json", parent_name]);
                }
                "chain" => {
                    write(
                        &root.join("middle.json"),
                        &json!({"include":parent_name,"modules":{"hook_events":{"middle":[]}}}),
                    );
                    wrapper["include"] = json!("middle.json");
                }
                "directory" => wrapper["include"] = json!(["inputs"]),
                _ => wrapper["include"] = json!(parent_name),
            }
            write(&source, &wrapper);
            write(&original, &wrapper);
            #[cfg(unix)]
            if route == "alias" {
                path = root.join("link.json");
                std::os::unix::fs::symlink(&source, &path).unwrap();
            }
            let parent_bytes = std::fs::read(&parent).unwrap();
            let target = config_builder_target_path(Some(&path)).unwrap();
            let mut cfg = AppConfig::load(Some(&path)).await.unwrap();
            let init = events(&cfg);
            assert_eq!(init, events(&AppConfig::load(Some(&oracle)).await.unwrap()));
            let mut saves = vec![];
            for pass in [1, 2] {
                cfg.tools.enabled = vec![format!("fixture.{pass}")];
                persist_config_builder(&target, &cfg).await.unwrap();
                let raw = read(&source);
                assert_eq!(raw.get("include"), wrapper.get("include"));
                assert_eq!(std::fs::read(&parent).unwrap(), parent_bytes);
                let loaded = AppConfig::load(Some(&path)).await.unwrap();
                assert_eq!(loaded.tools.enabled, cfg.tools.enabled);
                assert_eq!(loaded.modules.hooks, cfg.modules.hooks);
                assert!(loaded.modules.hooks.is_empty());
                assert_eq!(loaded.permissions.mode, cfg.permissions.mode);
                assert_eq!(init, events(&loaded));
                if route == "role" {
                    assert_eq!(
                        raw["agent_control"]["roles"][1],
                        wrapper["agent_control"]["roles"][1]
                    );
                    assert_eq!(raw.get("modules"), wrapper.get("modules"));
                }
                #[cfg(unix)]
                if route == "alias" {
                    assert!(path.is_symlink());
                }
                saves.push(std::fs::read_to_string(&source).unwrap());
                cfg = loaded;
            }
            write(&parent, &json!({"modules":{"hook_events":next}}));
            let updated = events(&AppConfig::load(Some(&path)).await.unwrap());
            let wanted = events(&AppConfig::load(Some(&oracle)).await.unwrap());
            writeln!(
                trace,
                "{}",
                json!(["file", route, i, local, init, wanted, updated, saves])
            )
            .unwrap();
        }
    }
    // Unrelated fields and diagnostics of each JSON section writer.
    let old = AppConfig::default();
    let mut new = old.clone();
    new.providers.get_mut("fake").unwrap().reasoning.effort = Some("low".into());
    new.modes.entry("day".to_owned()).or_default().title = Some("local".to_owned());
    for section in ["modes", "models", "providers", "reasoning"] {
        for (n, shape) in [
            None,
            Some(json!({})),
            Some(json!({"old":1})),
            Some(json!(null)),
            Some(json!([])),
            Some(json!(false)),
            Some(json!(1)),
            Some(json!("a")),
        ]
        .iter()
        .enumerate()
        {
            let mut source = json!({"untouched":true});
            if section == "reasoning" {
                source["models"] = json!({"fake":{}});
                if let Some(value) = shape {
                    source["models"]["fake"]["reasoning"] = value.clone();
                }
            } else if let Some(value) = shape {
                source[section] = value.clone();
            }
            let map = source.as_object_mut().unwrap();
            let outcome = if section == "modes" {
                behaviors::json(map, &new.modes, Some(&old.modes))
            } else {
                models::json_presets(
                    map,
                    if section == "reasoning" {
                        "models"
                    } else {
                        section
                    },
                    &new.providers,
                    Some(&old),
                )
            }
            .err()
            .map(|e| format!("{e:#}"));
            assert_eq!(outcome.is_none(), n < 3);
            assert_eq!(source["untouched"], true);
            writeln!(trace, "{}", json!(["section", section, n, outcome, source])).unwrap();
        }
    }
    for (i, initial) in [
        json!({}),
        json!({"components":{},"tools":{},"permissions":{},"agent_control":{}}),
    ]
    .iter()
    .enumerate()
    {
        let home = tempfile::tempdir().unwrap();
        let path = home.path().join("profile.json");
        write(&path, initial);
        let cfg = AppConfig::load(Some(&path)).await.unwrap();
        persist_config_builder_with_components(
            &path,
            &cfg,
            &BTreeSet::from(["absent".to_string()]),
            Some(&cfg.providers),
            None,
        )
        .await
        .unwrap();
        let raw = read(&path);
        assert_eq!(raw["components"], json!({}));
        writeln!(trace, "{}", json!(["components", i, raw])).unwrap();
    }
    for (i, invalid) in [
        json!({"include":false}),
        json!({"include":[{}]}),
        json!({"modules":{"hook_events":{"x":42}}}),
        json!({"schema_version":99}),
        json!({"tools":false}),
        json!({"components":false}),
    ]
    .iter()
    .enumerate()
    {
        let home = tempfile::tempdir().unwrap();
        let path = home.path().join("profile.json");
        write(&path, invalid);
        let bytes = std::fs::read(&path).unwrap();
        let err = persist_config_builder(&path, &AppConfig::default())
            .await
            .unwrap_err();
        assert_eq!(bytes, std::fs::read(&path).unwrap());
        writeln!(
            trace,
            "{}",
            json!([
                "reject",
                i,
                format!("{err:#}").replace(home.path().to_str().unwrap(), "HOME")
            ])
        )
        .unwrap();
    }
    let home = tempfile::tempdir().unwrap();
    let parent = home.path().join("base.json");
    let path = home.path().join("profile.json");
    let mut fixture = serde_json::to_value(crate::test_model::config()).unwrap();
    fixture["modules"]["hook_events"] = json!({"parent":["before_context"]});
    write(&parent, &fixture);
    write(
        &path,
        &json!({"include":"base.json","modules":{"hook_events":{"mine.id":[]}}}),
    );
    let loaded = AppConfig::load(Some(&path)).await.unwrap();
    assert!(loaded.modules.hooks.is_empty());
    let expected = events(&loaded);
    let server = AgentAppServer::launch(loaded, home.path().into(), Some(&path))
        .await
        .unwrap();
    let mut saves = vec![];
    for _ in 0..2 {
        server
            .set_config_builder(BTreeMap::new(), None, BTreeMap::new(), None, None, None)
            .await
            .unwrap();
        let active = events(&*server.config.read().await);
        let disk = AppConfig::load(Some(&path)).await.unwrap();
        assert!(disk.modules.hooks.is_empty());
        assert_eq!(active, expected);
        assert_eq!(events(&disk), expected);
        saves.push(read(&path)["modules"].clone());
    }
    server.shutdown().await;
    fixture["modules"]["hook_events"]["parent"] = json!(["before_model"]);
    write(&parent, &fixture);
    let observed = events(&AppConfig::load(Some(&path)).await.unwrap());
    writeln!(trace, "{}", json!(["server", expected, saves, observed])).unwrap();
    trace.flush().unwrap();
}
