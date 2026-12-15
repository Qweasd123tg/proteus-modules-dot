// Append to core/config/models_tests.rs in a disposable Core test checkout.
#[tokio::test]
async fn arch148_model_sections() {
    use std::{fs, io::Write};

    let mut trace = std::io::BufWriter::new(
        fs::File::create(std::env::var_os("ARCH148_TRACE").unwrap()).unwrap(),
    );
    let root = tempfile::tempdir().unwrap();
    let base = root.path().join("base.json");
    let entry = root.path().join("local.json");
    let role_name = "one~/two";
    let role_path = config_reference(&entry, role_name).unwrap();
    let mut totals = [[0; 2]; 2];
    for parent in 0..7 {
        for component in 0..16 {
            for settings in 0..10 {
                for mode in 0..3 {
                    let mut owner = json!({
                        "model":"main","models":{"main":{"provider":"fake","model":"large"}},
                        "components":{"shared":{"command":"same","exports":{
                            "model":{"fake":{},"extra":{},"unused":{}},
                            "tool":{"fake":{}}
                        }}},
                        "module_config":{"model":{"fake":{"implementation":"fake"},"extra":{"implementation":"backup"},"unused":{"unused":true}},"tool":{"fake":{"write":true}}}
                    });
                    match parent {
                        0 => (),
                        1 => owner["components"]["shared"]["exports"]["model"] = Value::Null,
                        2 => {
                            owner["components"]["shared"]["exports"]
                                .as_object_mut()
                                .unwrap()
                                .remove("model");
                        }
                        3 => {
                            owner["components"]["z"] = json!({"command":"second","exports":{"model":{"fake":{"description":"second"}}}})
                        }
                        4 => owner["module_config"]["model"] = json!({}),
                        5 => owner["module_config"]["model"] = json!(false),
                        6 => {
                            owner["components"]["z"] =
                                json!({"command":"invalid","exports":{"model":[]}})
                        }
                        _ => unreachable!(),
                    }
                    let mut child = match component {
                        0 => json!({}),
                        1 => json!({"components":{}}),
                        2 => json!({"components":{"shared":{"command":"same"}}}),
                        3 => json!({"components":{"shared":{"command":"same","exports":{}}}}),
                        4 => {
                            json!({"components":{"shared":{"command":"same","exports":{"tool":{"keep":{}}}}}})
                        }
                        5 => {
                            json!({"components":{"shared":{"command":"same","exports":{"model":{}}}}})
                        }
                        6 => {
                            json!({"components":{"shared":{"command":"same","exports":{"model":{"fake":null}}}}})
                        }
                        7 => {
                            json!({"components":{"local":{"command":"different","exports":{"model":{"fake":{}}}}}})
                        }
                        8 => {
                            json!({"components":{"local":{"command":"different","exports":{"model":{"fake":null}}}}})
                        }
                        9 => json!({"components":null}),
                        10 => json!({"components":{"shared":null}}),
                        11 => json!({"components":{"shared":{"command":"same","exports":null}}}),
                        12 => {
                            json!({"components":{"shared":{"command":"same","exports":{"model":null}}}})
                        }
                        13 => json!({"components":{"shared":{"command":"other","exports":false}}}),
                        14 => {
                            json!({"components":{"shared":{"command":"same","exports":{"model":[]}}}})
                        }
                        15 => {
                            json!({"components":{"local":{"command":"first","exports":{"model":{"fake":{}}}},"shared":{"command":"second","exports":{"model":{"fake":{"description":"duplicate"}}}}}})
                        }
                        _ => unreachable!(),
                    };
                    if settings != 0 {
                        child["module_config"] = match settings {
                            1 => Value::Null,
                            2 => json!(false),
                            3 => json!([]),
                            4 => json!({}),
                            5 => json!({"tool":{"keep":{}}}),
                            6 => json!({"model":null}),
                            7 => json!({"model":[]}),
                            8 => json!({"model":{"fake":null,"extra":{"custom":true}}}),
                            9 => json!({"model":{"fake":{"custom":"local"}}}),
                            _ => unreachable!(),
                        };
                    }
                    match mode {
                        0 => (),
                        1 => {
                            child["providers"] =
                                json!({"private":{"provider":"own","model":"own"}});
                            child["active_provider"] = json!("private");
                        }
                        2 => {
                            child["models"] =
                                json!({"second":{"provider":"extra","model":"small"}});
                            child["agent_control"] = json!({"roles":[{"name":"inner","description":"inner","config":{"model":"second"}}]});
                        }
                        _ => unreachable!(),
                    }
                    let original = child.clone();
                    let mut local = json!({"agent_control":{"roles":[{"name":role_name,"description":"role","config":child}]}});
                    let mut merged = owner.clone();
                    merged["agent_control"] = local["agent_control"].clone();
                    let result = normalize_model_sources(&mut merged).map_err(|e| format!("{e:#}"));
                    totals[0][usize::from(result.is_err())] += 1;
                    let current = &merged["agent_control"]["roles"][0]["config"];
                    if mode == 1 {
                        assert!(result.is_ok(), "{result:?}");
                        for key in ["components", "module_config"] {
                            assert_eq!(current.get(key), original.get(key));
                        }
                    } else if parent == 0 && mode == 0 {
                        let expected = match component {
                            9 => Some("components must be an object"),
                            10 => Some("component must be an object"),
                            11 => Some("component exports must be an object"),
                            12 | 14 => Some("model exports must be an object"),
                            13 => Some("conflicting model component binding"),
                            _ => match settings {
                                1..=3 => Some("module_config must be an object"),
                                6 | 7 => Some("model settings must be an object"),
                                _ => None,
                            },
                        };
                        if let Some(message) = expected {
                            assert!(
                                result.as_ref().unwrap_err().contains(message),
                                "{component} {settings} {result:?}"
                            );
                        } else {
                            assert!(result.is_ok(), "{component} {settings} {result:?}");
                            if matches!(component, 6 | 7 | 8 | 15) {
                                assert_eq!(current["components"], original["components"]);
                            } else {
                                let exports = &current["components"]["shared"]["exports"];
                                assert_eq!(exports["model"], json!({"fake":{}}));
                                assert_eq!(
                                    exports.get("tool"),
                                    original["components"]["shared"]["exports"].get("tool")
                                );
                            }
                            let settings_map = &current["module_config"]["model"];
                            assert_eq!(
                                settings_map.get("fake"),
                                original["module_config"]["model"]
                                    .get("fake")
                                    .or_else(|| owner["module_config"]["model"].get("fake"))
                            );
                            assert!(settings_map.get("unused").is_none());
                            assert_eq!(
                                current["module_config"].get("tool"),
                                original["module_config"].get("tool")
                            );
                        }
                    }
                    writeln!(
                        trace,
                        "{}",
                        json!([
                            "normalize",
                            parent,
                            component,
                            settings,
                            mode,
                            result,
                            current
                        ])
                    )
                    .unwrap();
                    if parent == 0 && mode == 0 {
                        local["include"] = json!("base.json");
                        let source = serde_json::to_vec(&owner).unwrap();
                        let profile = serde_json::to_vec(&local).unwrap();
                        fs::write(&base, &source).unwrap();
                        fs::write(&entry, &profile).unwrap();
                        let loaded = AppConfig::load(Some(&role_path))
                            .await
                            .map(|cfg| {
                                json!([
                                    cfg.components,
                                    cfg.module_config,
                                    cfg.providers,
                                    cfg.active_provider,
                                    cfg.tools.enabled
                                ])
                            })
                            .map_err(|e| {
                                format!("{e:#}").replace(root.path().to_str().unwrap(), "<DIR>")
                            });
                        totals[1][usize::from(loaded.is_err())] += 1;
                        assert_eq!(fs::read(&base).unwrap(), source);
                        assert_eq!(fs::read(&entry).unwrap(), profile);
                        writeln!(trace, "{}", json!(["file", component, settings, loaded]))
                            .unwrap();
                    }
                }
            }
        }
    }
    trace.flush().unwrap();
    eprintln!("ARCH148 [success, failure] normalize/file: {totals:?}");
}
