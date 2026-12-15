#[tokio::test]
async fn arch145_source_model_routes() {
    use std::{fs, io::Write};
    let mut trace = std::io::BufWriter::new(
        fs::File::create(std::env::var_os("ARCH145_TRACE").unwrap()).unwrap(),
    );
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path();
    let role = "local/role~one";
    let mut totals = [[0; 2]; 3];
    for id in ["spare", "Δ.one", "a/b~c", "0"] {
        for parent_case in 0..8 {
            for child_case in 0..10 {
                let mut parent = json!({"shared":{"command":"parent",
                    "exports":{"model":{id:{},"nearby":{}},"tool":{id:{}}}}});
                match parent_case {
                    0 => (),
                    1 => parent["shared"]["exports"]["model"] = Value::Null,
                    2 => parent["shared"]["exports"]["model"] = json!([{}]),
                    3 => {
                        parent["shared"]["exports"]
                            .as_object_mut()
                            .unwrap()
                            .remove("model")
                            .unwrap();
                    }
                    // Construct the first component first even when JSON preserves insertion order.
                    4 => {
                        parent = json!({"a":{"command":"first","exports":{"model":false}},"shared":parent["shared"]})
                    }
                    5 => parent["z"] = json!({"command":"last","exports":{"model":"invalid"}}),
                    6 => parent["z"] = json!({"command":"duplicate","exports":{"model":{id:{}}}}),
                    7 => parent["a"] = json!("malformed unrelated component"),
                    _ => unreachable!(),
                }
                let child = match child_case {
                    0 => json!({}),
                    1 => {
                        json!({"components":{"local":{"command":"own","exports":{"model":{id:{}}}}}})
                    }
                    2 => {
                        json!({"components":{"local":{"command":"own","exports":{"tool":{id:{}},"model":{format!("{id}.extra"): {}}}}}})
                    }
                    3 => {
                        json!({"components":{"local":{"command":"own","exports":{"model":{id:null}}}}})
                    }
                    4 => {
                        json!({"components":{"shared":{"command":"other","exports":{"tool":{id:{}}}}}})
                    }
                    5 => json!({"components":{"shared":{"command":"parent","exports":false}}}),
                    6 => {
                        json!({"components":{"shared":{"command":"parent","exports":{"model":[{}]}}}})
                    }
                    7 => {
                        json!({"active_provider":"private","providers":{"private":{"provider":"fake","model":"private"}}})
                    }
                    8 => json!({"model":"main"}),
                    9 => json!({"model":"missing"}),
                    _ => unreachable!(),
                };
                let mut source = json!({"model":"main","models":{"main":{"provider":id,"model":"small"}},
                    "components":parent,"module_config":{"model":{id:{"implementation":"fake"}}},
                    "agent_control":{"roles":[{"name":role,"description":"local","config":child}]}});
                if child_case == 8 {
                    source["agent_control"]["roles"][0]["model"] = json!("main");
                }
                let path = root.join("profile.json");
                let bytes = serde_json::to_vec(&source).unwrap();
                fs::write(&path, &bytes).unwrap();
                let raw = normalize_model_sources(&mut source).map_err(|e| format!("{e:#}"));
                totals[0][usize::from(raw.is_err())] += 1;
                let child_path = config_reference(&path, role).unwrap();
                let loaded = AppConfig::load(Some(&child_path))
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
                    .map_err(|e| format!("{e:#}").replace(root.to_str().unwrap(), "<DIR>"));
                totals[1][usize::from(loaded.is_err())] += 1;
                assert_eq!(fs::read(&path).unwrap(), bytes);
                let cfg = &source["agent_control"]["roles"][0]["config"];
                if child_case == 7 {
                    assert!(raw.is_ok() && loaded.is_ok());
                    assert!(cfg.get("components").is_none());
                }
                if child_case == 8 {
                    assert!(raw.as_ref().unwrap_err().contains("choose model either"));
                }
                if child_case == 9 {
                    assert!(raw.as_ref().unwrap_err().contains("unknown model alias"));
                }
                if parent_case == 0 && matches!(child_case, 1 | 3) {
                    assert!(raw.is_ok());
                    assert!(cfg["components"].get("shared").is_none());
                }
                if parent_case == 0 && matches!(child_case, 0 | 2) {
                    assert!(raw.is_ok() && loaded.is_ok());
                    assert_eq!(
                        cfg["components"]["shared"]["exports"],
                        json!({"model":{id:{}}})
                    );
                }
                if child_case == 4 && matches!(parent_case, 0 | 5) {
                    assert!(
                        raw.as_ref()
                            .unwrap_err()
                            .contains("conflicting model component")
                    );
                }
                if child_case == 4 && parent_case == 4 {
                    assert!(raw.as_ref().unwrap_err().contains("model exports must"));
                }
                writeln!(
                    trace,
                    "{}",
                    json!(["inherit", id, parent_case, child_case, raw, cfg, loaded])
                )
                .unwrap();
            }
        }
        for mode in ["json", "toml", "overlay", "inline"] {
            for local_case in 0..5 {
                for inherited_case in 0..6 {
                    let fixture = tempfile::tempdir().unwrap();
                    let dir = fixture.path();
                    let mut local = json!({"components":{"shared":{"command":"parent","exports":{"tool":{id:{}}}}}});
                    match local_case {
                        0 => (),
                        1 => local["components"]["shared"]["exports"]["model"] = json!({id:{}}),
                        2 => {
                            local["components"]["shared"]["exports"]["model"] = json!({id:{}});
                            local["components"]["peer"] =
                                json!({"command":"peer","exports":{"model":{id:{}}}});
                        }
                        3 => local["components"]["shared"]["exports"]["model"] = json!([{}]),
                        4 => local = json!({}),
                        _ => unreachable!(),
                    }
                    let inherited = match inherited_case {
                        0 => json!({}),
                        1 => json!({"components":{"shared":{"exports":{"model":{id:{}}}}}}),
                        2 => json!({"components":{"elsewhere":{"exports":{"model":{id:null}}}}}),
                        3 => json!({"components":{"elsewhere":{"exports":{"model":[{}]}}}}),
                        4 => {
                            json!({"components":{"elsewhere":{"exports":{"tool":{id:{}},"MODEL":{id:{}},"model":{format!("{id}.extra"):{}}}}}})
                        }
                        5 => json!({"schema_version":999}),
                        _ => unreachable!(),
                    };
                    let base = dir.join("base.json");
                    let base_bytes = serde_json::to_vec(&inherited).unwrap();
                    fs::write(&base, &base_bytes).unwrap();
                    let physical = dir.join(match mode {
                        "json" | "inline" => "profile.json",
                        "toml" => "profile.toml",
                        _ => "config-builder.toml",
                    });
                    if mode == "inline" {
                        local = json!({"agent_control":{"roles":[{"name":role,"config":local}]}});
                    }
                    if mode != "overlay" {
                        local["include"] = json!("base.json");
                    }
                    let local_bytes = if mode == "toml" || mode == "overlay" {
                        toml::to_string(&local).unwrap().into_bytes()
                    } else {
                        serde_json::to_vec(&local).unwrap()
                    };
                    fs::write(&physical, &local_bytes).unwrap();
                    let path = if mode == "inline" {
                        config_reference(&physical, role).unwrap()
                    } else {
                        physical.clone()
                    };
                    let actual = AppConfig::ensure_local_model_connection(&path, id)
                        .map_err(|e| format!("{e:#}").replace(dir.to_str().unwrap(), "<DIR>"));
                    totals[2][usize::from(actual.is_err())] += 1;
                    let expected_error = match (local_case, inherited_case, mode) {
                        (0 | 3 | 4, _, _) => Some("is inherited"),
                        (_, 5, _) => Some("unsupported schema_version"),
                        (_, 1 | 2, m) if m != "inline" => Some("also inherited"),
                        _ => None,
                    };
                    if let Some(text) = expected_error {
                        assert!(
                            actual.as_ref().unwrap_err().contains(text),
                            "{mode} {id} {local_case} {inherited_case}: {actual:?}"
                        );
                    } else {
                        assert!(
                            actual.is_ok(),
                            "{mode} {id} {local_case} {inherited_case}: {actual:?}"
                        );
                    }
                    assert_eq!(fs::read(&base).unwrap(), base_bytes);
                    assert_eq!(fs::read(&physical).unwrap(), local_bytes);
                    writeln!(
                        trace,
                        "{}",
                        json!(["remove", id, mode, local_case, inherited_case, actual])
                    )
                    .unwrap();
                }
            }
        }
    }
    trace.flush().unwrap();
    eprintln!("ARCH145 [success, failure] normalize/load/remove: {totals:?}");
}
