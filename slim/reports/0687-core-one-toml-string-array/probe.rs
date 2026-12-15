// Inject only in the test module of a disposable Core checkout.
// All profiles are synthetic. No hooks are registered or invoked by the server.
#[tokio::test]
async fn arch149_config_roundtrip() {
    use serde_json::json;
    use std::io::Write;
    let mut trace = std::io::BufWriter::new(
        std::fs::File::create(std::env::var_os("ARCH149_TRACE").unwrap()).unwrap(),
    );
    fn events(c: &AppConfig) -> Value {
        serde_json::to_value(&c.modules.hook_events).unwrap()
    }
    fn write(path: &Path, source: &Value) {
        let data = if path.extension().unwrap() == "json" {
            serde_json::to_string_pretty(source).unwrap()
        } else {
            toml::to_string_pretty(source).unwrap()
        };
        std::fs::write(path, data).unwrap();
    }
    fn read(path: &Path) -> (Value, String) {
        let text = std::fs::read_to_string(path).unwrap();
        let raw = if path.extension().unwrap() == "json" {
            serde_json::from_str::<Value>(&text).unwrap()
        } else {
            serde_json::to_value(toml::from_str::<toml::Value>(&text).unwrap()).unwrap()
        };
        (raw, text)
    }
    let maps = [
        Value::Null,
        json!({}),
        json!({"audit.local":[]}),
        json!({"audit.local":["before_context"]}),
        json!({"audit.local":["before_stop","before_model","before_stop"],"α β":[]}),
        json!({"list / 1":["turn_started","before_tool_selection","before_context","before_model","before_tool","after_tool","before_stop","turn_settled"],"雪.雪":["turn_settled"],"a\"b":[]}),
    ];
    for (n, map) in maps.iter().enumerate() {
        for route in [
            "toml",
            "json",
            "bootstrap",
            "dir",
            "overlay",
            "include",
            "role",
            "role_json",
            "nested",
            "link",
        ] {
            let home = tempfile::tempdir().unwrap();
            let root = home.path();
            let mut modules =
                json!({"hooks":[],"workflow":"plan","context":"compose","policy":"ask"});
            if !map.is_null() {
                modules["hook_events"] = map.clone();
            }
            let data = json!({"modules":modules,"runtime":{"model_timeout_ms":98765}});
            let mut path = root.join(if route.ends_with("json") {
                "agent.json"
            } else {
                "agent.toml"
            });
            let mut source = path.clone();
            let parent = root.join("fragment.toml");
            let mut cfg = match route {
                "bootstrap" => serde_json::from_value(data).unwrap(),
                "dir" | "overlay" => {
                    write(&parent, &data);
                    path = root.into();
                    source = config_builder_target_path(Some(&path)).unwrap();
                    if route == "overlay" {
                        write(&source, &data);
                    }
                    AppConfig::load(Some(&path)).await.unwrap()
                }
                "include" => {
                    std::fs::write(&parent, "[modules.hook_events]\nparent=['before_model']\n")
                        .unwrap();
                    let mut wrapper = data;
                    wrapper["include"] = json!("fragment.toml");
                    write(&path, &wrapper);
                    AppConfig::load(Some(&path)).await.unwrap()
                }
                "role" | "role_json" | "nested" => {
                    let role = |child: Value| {
                        json!({"agent_control":{"roles":[
                        {"name":"editor","description":"editor","config":child},
                        {"name":"other","description":"other","config":{"runtime":{"model_timeout_ms":45678}}}
                    ]},"modules":{"hook_events":{"outer":["before_context"]}}})
                    };
                    let depth = if route == "nested" { 2 } else { 1 };
                    let mut body = data;
                    for _ in 0..depth {
                        body = role(body);
                        path = crate::core::config_reference(&path, "editor").unwrap();
                    }
                    write(&source, &body);
                    AppConfig::load(Some(&path)).await.unwrap()
                }
                _ => {
                    write(&path, &data);
                    #[cfg(unix)]
                    if route == "link" {
                        path = root.join("alias.toml");
                        std::os::unix::fs::symlink(&source, &path).unwrap();
                    }
                    AppConfig::load(Some(&path)).await.unwrap()
                }
            };
            let expected = events(&cfg);
            let target = config_builder_target_path(Some(&path)).unwrap();
            assert_eq!(crate::core::physical_config_path(&target), source);
            for pass in 1..=2 {
                cfg.tools.enabled = vec![format!("sample.{pass}")];
                persist_config_builder(&target, &cfg).await.unwrap();
                let (mut raw, text) = read(&source);
                for _ in 0..if route == "nested" {
                    2
                } else if route.starts_with("role") {
                    1
                } else {
                    0
                } {
                    assert_eq!(
                        raw["modules"]["hook_events"]["outer"],
                        json!(["before_context"])
                    );
                    assert_eq!(
                        raw["agent_control"]["roles"][1]["config"]["runtime"]["model_timeout_ms"],
                        45678
                    );
                    raw = raw["agent_control"]["roles"][0]["config"].take();
                }
                let loaded = AppConfig::load(Some(&path)).await.unwrap();
                assert_eq!(loaded.tools.enabled, cfg.tools.enabled);
                assert_eq!(loaded.modules.hooks, cfg.modules.hooks);
                assert_eq!(loaded.modules.workflow, cfg.modules.workflow);
                assert_eq!(loaded.modules.context, cfg.modules.context);
                assert_eq!(loaded.modules.policy, cfg.modules.policy);
                assert_eq!(loaded.permissions.mode, cfg.permissions.mode);
                if route == "include" {
                    assert!(raw["modules"]["hook_events"].get("parent").is_none());
                }
                #[cfg(unix)]
                if route == "link" {
                    assert!(path.is_symlink());
                }
                writeln!(
                    trace,
                    "{}",
                    json!([
                        "round",
                        route,
                        n,
                        pass,
                        expected,
                        events(&loaded),
                        raw["modules"]["hook_events"],
                        text
                    ])
                )
                .unwrap();
                cfg = loaded;
            }
            if route == "include" {
                std::fs::write(&parent, "[modules.hook_events]\nparent=['turn_settled']\n")
                    .unwrap();
                let loaded = AppConfig::load(Some(&path)).await.unwrap();
                assert_eq!(events(&loaded)["parent"], json!(["turn_settled"]));
            }
        }
    }
    for (id,source) in [
        "modules = { hooks = [], hook_events = { 'x.y' = ['before_context'] } }\n",
        "modules.hook_events.'x.y' = ['before_context'] # local\n",
        "[modules]\nhook_events.'x.y' = ['before_context']\n",
        "[modules.hook_events]\n'x.y' = [\n'before_context', # local\n]\n[modules]\nhooks=[]\n",
        "# profile\n[runtime]\nmodel_timeout_ms=12345\n[modules.hook_events]\n'x.y'=['before_context'] # local\n[tools]\nenabled=[]\n",
        "agent_control.roles = [{ name='editor', description='editor', config = { modules={hook_events={'x.y'=['before_context']}} } }]\n"
    ].into_iter().enumerate(){
        let home=tempfile::tempdir().unwrap();
        let source_path=home.path().join("profile.toml");
        std::fs::write(&source_path,source).unwrap();
        let path=if id==5{crate::core::config_reference(&source_path,"editor").unwrap()}else{source_path.clone()};
        let mut cfg=AppConfig::load(Some(&path)).await.unwrap();
        let expected=events(&cfg);
        for pass in 1..=2{
            persist_config_builder(&path,&cfg).await.unwrap();
            let (_,text)=read(&source_path);
            cfg=AppConfig::load(Some(&path)).await.unwrap();
            writeln!(trace,"{}",json!(["shape",id,pass,expected,events(&cfg),text])).unwrap();
        }
    }
    // Exercise all four list writers, including escaping, order and duplicate values.
    // No process is built from these serialization-only fixtures.
    for (i, seq) in [
        vec![],
        vec!["a"],
        vec!["m", "a", "z"],
        vec!["a", "a"],
        vec![""],
        vec![
            "雪",
            "строка",
            "\n",
            "'",
            "\\",
            "\t",
            "\"",
            "α.β",
            "#",
            ";[]",
            "\r\n",
        ],
        vec![" / ", "# comment", "\u{1f}", "\u{7f}"],
        vec!["em\u{300}", "é", "🐙"],
    ]
    .into_iter()
    .enumerate()
    {
        for size in [0, 1, 2, 7, 25, 63] {
            let home = tempfile::tempdir().unwrap();
            let path = home.path().join("profile.toml");
            std::fs::write(&path,"# test\n[modes.local]\ntools=['old'] # keep\nhooks=['old']\n[models.local]\nprovider='fake'\nmodel='sample'\nreasoning_efforts=['old'] # preserve\n").unwrap();
            let mut cfg = AppConfig::load(Some(&path)).await.unwrap();
            let list = seq
                .iter()
                .cycle()
                .take(size)
                .map(|s| s.to_string())
                .collect::<Vec<_>>();
            cfg.modules.hooks = list.clone();
            cfg.tools.enabled = list.clone();
            cfg.providers.get_mut("local").unwrap().reasoning_efforts = list.clone();
            let mode = cfg.modes.get_mut("local").unwrap();
            mode.tools = Some(list.clone());
            mode.hooks = Some(list.clone());
            persist_config_builder(&path, &cfg).await.unwrap();
            let (raw, text) = read(&path);
            for key in [
                "/modules/hooks",
                "/tools/enabled",
                "/models/local/reasoning_efforts",
                "/modes/local/tools",
                "/modes/local/hooks",
            ] {
                assert_eq!(raw.pointer(key), Some(&json!(list)), "{key}");
            }
            assert!(text.contains("# keep") && text.contains("# preserve"));
            writeln!(trace, "{}", json!(["lists", i, size, text])).unwrap();
        }
    }
    for ext in ["toml", "json"] {
        let home = tempfile::tempdir().unwrap();
        let path = home.path().join(format!("profile.{ext}"));
        let mut cfg = crate::test_model::config();
        assert!(cfg.modules.hooks.is_empty());
        cfg.modules.hook_events = serde_json::from_value(maps[4].clone()).unwrap();
        let serialized = if ext == "toml" {
            toml::to_string_pretty(&cfg).unwrap()
        } else {
            serde_json::to_string_pretty(&cfg).unwrap()
        };
        std::fs::write(&path, serialized).unwrap();
        let cfg = AppConfig::load(Some(&path)).await.unwrap();
        let expected = events(&cfg);
        let server = AgentAppServer::launch(cfg, home.path().into(), Some(&path))
            .await
            .unwrap();
        server
            .set_config_builder(BTreeMap::new(), None, BTreeMap::new(), None, None, None)
            .await
            .unwrap();
        let active = events(&*server.config.read().await);
        server.shutdown().await;
        let loaded = AppConfig::load(Some(&path)).await.unwrap();
        assert!(loaded.modules.hooks.is_empty());
        assert_eq!(active, expected);
        writeln!(
            trace,
            "{}",
            json!(["server", ext, expected, active, events(&loaded)])
        )
        .unwrap();
    }
    trace.flush().unwrap();
}
