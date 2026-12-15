// Standalone Linux probe. Append to the existing models_tests.rs in a disposable checkout.
#[cfg(target_os = "linux")]
mod arch146 {
    use super::super::super::{AppConfig, ConfigInputs, ModelSourceEdits, config_reference};
    use serde_json::{Value, json};
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        cell::Cell,
        fs,
        io::Write,
        os::unix::fs::symlink,
        path::{Path, PathBuf},
    };

    // Count requested bytes on the current runtime thread; not RSS or live memory.
    std::thread_local! {
        static COUNT: Cell<Option<(usize, usize)>> = const { Cell::new(None) };
    }
    struct CountAlloc;
    #[global_allocator]
    static ALLOC: CountAlloc = CountAlloc;

    fn record(n: usize) {
        let _ = COUNT.try_with(|counter| {
            if let Some((calls, bytes)) = counter.get() {
                counter.set(Some((calls.wrapping_add(1), bytes.wrapping_add(n))));
            }
        });
    }

    // SAFETY: each operation delegates exactly the original request to System,
    // without modifying the pointers or allocating inside the accounting code.
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            record(layout.size());
            unsafe { System.alloc(layout) }
        }

        unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
            record(layout.size());
            unsafe { System.alloc_zeroed(layout) }
        }

        unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
            unsafe { System.dealloc(p, layout) }
        }

        unsafe fn realloc(&self, p: *mut u8, layout: Layout, n: usize) -> *mut u8 {
            record(n);
            unsafe { System.realloc(p, layout, n) }
        }
    }

    fn projection(config: anyhow::Result<AppConfig>, dir: &Path) -> Value {
        let output = config
            .map(|cfg| {
                let src = &cfg.model_source;
                json!([
                    cfg,
                    src.catalogue_writable,
                    src.choice,
                    src.resolved_choice,
                    src.choice_writable,
                    cfg.behavior_source.writable,
                    src.roles
                        .iter()
                        .map(|r| json!([
                            r.name,
                            r.model,
                            r.editable,
                            r.description,
                            r.child_choice
                        ]))
                        .collect::<Vec<_>>()
                ])
            })
            .map_err(|e| format!("{e:#}"));
        let text = serde_json::to_string(&output)
            .unwrap()
            .replace(dir.to_str().unwrap(), "<DIR>");
        serde_json::from_str(&text).unwrap()
    }

    fn presets() -> Value {
        json!({
            "Δ/p~1":{"provider":"fake","model":"tiny","stream":false,"reasoning_efforts":["low","high"],"reasoning":{"effort":"high","summary":true,"budget_tokens":4294967295u32}},
            "beta":{"provider":"fake","model":"short"},
            "alpha":{"provider":"fake","model":"long"}
        })
    }

    fn profile(n: usize) -> Value {
        let mut doc = json!({"models":presets(), "model":"alpha",
          "agent_control":{"roles":[{"name":"one/two~","description":"role","config":{
            "agent_control":{"roles":[{"name":"nested","description":"inner","config":{}}]}
          }}]}
        });
        let child = "/agent_control/roles/0/config";
        match n {
            0 => (),
            1 => doc = json!({"active_provider":"alpha","providers":presets()}),
            2 => doc = json!({}),
            3 => doc = json!({"models":{},"model":null}),
            4 => doc = json!({"include":"parent.json","model":"beta"}),
            5 => {
                doc = json!({"include":["parent.json","supplement.json"],"models":{"alpha":{"model":"override"}}})
            }
            6 => doc.pointer_mut(child).unwrap()["model"] = json!("beta"),
            7 => {
                doc.pointer_mut(child).unwrap()["models"] =
                    json!({"beta":{"provider":"fake","model":"local"}})
            }
            8 => doc["agent_control"]["roles"][0]["model"] = json!("beta"),
            9 => doc["agent_control"]["roles"][0]["execution"] = json!("workflow"),
            10 => {
                *doc.pointer_mut(child).unwrap() =
                    json!({"providers":presets(),"active_provider":"beta"})
            }
            11 => doc["models"]["alpha"]["budget_tokens"] = json!(4294967296u64),
            12 => doc["models"]["beta"]["provider"] = json!(" "),
            13 => doc["models"]["beta"]["reasoning_efforts"] = json!([false]),
            14 => doc["model"] = json!("unknown"),
            15 => doc["models"]["Δ/p~1"]["effort"] = json!("high"),
            16 => doc["providers"] = json!({}),
            17 => doc["models"] = json!(true),
            18 => doc = json!({"providers":{"alpha":{}},"active_provider":"alpha"}),
            19 => doc = json!({"providers":{"alpha":{"extra":"no"}}}),
            20 => doc["agent_control"]["roles"][0]["config"] = json!("/external.toml"),
            21 => doc = json!({"models":presets(),"active_provider":"alpha","model":null}),
            22 => doc["models"]["alpha"]["unrecognized"] = json!("no"),
            23 => doc["agent_control"]["roles"][0]["config"]["model"] = json!(null),
            24 => doc["models"]["  "] = json!({"provider":"fake","model":"empty"}),
            25 => doc["agent_control"]["roles"][0]["config"]["models"] = presets(),
            26 => {
                doc = json!({"include":"parent.json","agent_control":{"roles":[{"name":"one/two~","description":"role","config":{"model":"beta"}}]}})
            }
            27 => doc = json!({"include":"bad-version.json","models":presets()}),
            _ => unreachable!(),
        }
        doc
    }

    fn edits(n: usize) -> ModelSourceEdits {
        let mut proposal = ModelSourceEdits::default();
        match n {
            0 => (),
            1 => proposal.selected = Some(Some("beta".into())),
            2 => proposal.selected = Some(None),
            3 => proposal.selected = Some(Some("unknown".into())),
            4 => proposal.selected = Some(Some(" ".into())),
            5 => proposal.presets = Some(serde_json::from_value(presets()).unwrap()),
            6 => proposal.presets = Some(Default::default()),
            7 => {
                proposal
                    .roles
                    .insert("one/two~".into(), Some("beta".into()));
            }
            8 => {
                proposal.roles.insert("one/two~".into(), None);
            }
            9 => {
                proposal.roles.insert("nested".into(), Some("alpha".into()));
            }
            10 => {
                proposal.presets = Some(serde_json::from_value(presets()).unwrap());
                proposal.selected = Some(Some("Δ/p~1".into()));
            }
            11 => {
                proposal.roles.insert("missing".into(), None);
                proposal.presets = Some(Default::default());
            }
            _ => unreachable!(),
        }
        proposal
    }

    fn selected(path: &Path, depth: usize) -> PathBuf {
        let mut value = path.to_owned();
        for name in ["one/two~", "nested"].iter().take(depth) {
            value = config_reference(&value, name).unwrap();
        }
        value
    }

    #[tokio::test]
    async fn catalogue_matrix() {
        let mut trace = fs::File::create(std::env::var("ARCH146_TRACE").unwrap()).unwrap();
        let tmp = tempfile::tempdir().unwrap();
        let dir = tmp.path();
        let parent = dir.join("parent.json");
        let root = dir.join("root.json");
        let content = serde_json::to_vec(&profile(0)).unwrap();
        fs::write(&parent, &content).unwrap();
        fs::write(dir.join("supplement.json"), br#"{"model":"beta"}"#).unwrap();
        fs::write(dir.join("bad-version.json"), br#"{"schema_version":999}"#).unwrap();
        let mut total = 0;
        let mut emit = |row: Value| {
            writeln!(trace, "{}", row).unwrap();
            total += 1;
        };
        for n in 0..28 {
            let bytes = serde_json::to_vec(&profile(n)).unwrap();
            fs::write(&root, &bytes).unwrap();
            for d in 0..3 {
                let path = selected(&root, d);
                for e in 0..12 {
                    let out = projection(
                        AppConfig::load_with_settings_edits(&path, Some(&edits(e)), None).await,
                        dir,
                    );
                    emit(json!(["json", n, d, e, out]));
                }
            }
            assert_eq!(fs::read(&root).unwrap(), bytes);
            assert_eq!(fs::read(&parent).unwrap(), content);
        }

        let toml = dir.join("alias.toml");
        let mapped = dir.join("same.json");
        symlink(&root, &toml).unwrap();
        symlink(&root, &mapped).unwrap();
        let toml_real = dir.join("source.toml");
        let mapped_json = dir.join("alias.json");
        symlink(&toml_real, &mapped_json).unwrap();
        let package = dir.join("package");
        fs::create_dir(&package).unwrap();
        fs::write(package.join("a.json"), &content).unwrap();
        fs::write(package.join("config-builder.toml"), "model='beta'").unwrap();
        for n in [0, 1, 2, 4, 6, 7, 8, 10, 11, 16, 18, 20, 24, 26, 27] {
            let value = profile(n);
            let bytes = serde_json::to_vec(&value).unwrap();
            let toml_bytes = toml::to_string(&value).unwrap();
            fs::write(&root, &bytes).unwrap();
            fs::write(&toml_real, &toml_bytes).unwrap();
            for (kind, file) in [
                ("toml", &toml_real),
                ("json-json", &mapped),
                ("toml-json", &toml),
                ("json-toml", &mapped_json),
                ("dir", &package),
            ] {
                for e in [0, 1, 5, 10] {
                    let out = projection(
                        AppConfig::load_with_settings_edits(file, Some(&edits(e)), None).await,
                        dir,
                    );
                    emit(json!([kind, n, 0, e, out]));
                }
            }
            assert_eq!(fs::read(&root).unwrap(), bytes);
            assert_eq!(fs::read_to_string(&toml_real).unwrap(), toml_bytes);
        }

        // A FIFO include establishes a deterministic edit boundary after the first
        // root read. The writer only ever replaces our temporary root document.
        let gate = dir.join("gate.json");
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&gate)
                .status()
                .unwrap()
                .success()
        );
        for (kind, b) in [
            ("bad-version", br#"{"schema_version":777}"#.as_slice()),
            ("malformed", b"{"),
            (
                "new-owner",
                br#"{"models":{"other":{"provider":"fake","model":"b"}}}"#,
            ),
        ] {
            for mode in ["watch", "preview"] {
                fs::write(&root,br#"{"include":"gate.json","models":{"alpha":{"provider":"fake","model":"a"}},"model":"alpha"}"#).unwrap();
                let writer = std::thread::spawn({
                    let file = root.clone();
                    let at = gate.clone();
                    move || {
                        let mut pipe = fs::OpenOptions::new().write(true).open(&at).unwrap();
                        let new = file.with_extension("next");
                        fs::write(&new, b).unwrap();
                        fs::rename(&new, &file).unwrap();
                        pipe.write_all(b"{}").unwrap();
                    }
                });
                let mut inputs = ConfigInputs::watching();
                let first = if mode == "watch" {
                    AppConfig::load_observed(Some(&root), &mut inputs).await
                } else {
                    AppConfig::load_with_settings_edits(&root, Some(&edits(5)), None).await
                };
                writer.join().unwrap();
                if mode == "watch" {
                    assert!(!inputs.is_current());
                }
                assert_eq!(fs::read(&root).unwrap(), b);
                let mut after = ConfigInputs::watching();
                let next = AppConfig::load_observed(Some(&root), &mut after).await;
                assert!(after.is_current());
                emit(json!([
                    "swap",
                    kind,
                    mode,
                    projection(first, dir),
                    projection(next, dir)
                ]));
            }
        }

        for count in [1, 64, 1024] {
            let mut map = serde_json::Map::new();
            for i in (0..count).rev() {
                map.insert(format!("alias-{i}"),json!({"provider":"fake","model":format!("name-{i}"),"reasoning_efforts":["low","high"],"reasoning":{"effort":"low","summary":true}}));
            }
            let bytes = serde_json::to_vec(&json!({"models":map,"model":"alias-0"})).unwrap();
            fs::write(&root, &bytes).unwrap();
            let edit = ModelSourceEdits {
                selected: Some(Some("alias-0".to_string())),
                ..Default::default()
            };
            for i in 0..4 {
                COUNT.with(|c| c.set(Some((0, 0))));
                let result = AppConfig::load_with_settings_edits(&root, Some(&edit), None)
                    .await
                    .unwrap();
                let (calls, bytes) = COUNT.with(|c| c.replace(None).unwrap());
                assert_eq!(result.providers.len(), count);
                assert!(result.model_source.catalogue_writable);
                eprintln!("ARCH146 count={count} round={i} calls={calls} bytes={bytes}");
                if i == 0 {
                    emit(json!(["bulk", count, projection(Ok(result), dir)]));
                }
            }
            assert_eq!(bytes, fs::read(&root).unwrap());
        }
        assert_eq!(total, 1317);
    }
}
