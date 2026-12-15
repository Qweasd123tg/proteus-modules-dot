// For a disposable Linux checkout only. See instrument.py for the event tap sites.
#[cfg(all(test, target_os = "linux"))]
pub(super) mod arch147 {
    use super::super::{AppConfig, ConfigInputs, ModelSourceEdits, config_reference};
    use serde_json::{Value, json};
    use std::{
        cell::RefCell,
        collections::BTreeMap,
        fs,
        io::Write,
        os::unix::fs::symlink,
        path::{Path, PathBuf},
    };

    type Events = Vec<(&'static str, PathBuf)>;
    thread_local! {static EVENTS:RefCell<Option<Events>>=const{RefCell::new(None)};}
    pub(in crate::core::config) fn mark(kind: &'static str, path: &Path) {
        EVENTS.with(|cell| {
            if let Some(events) = cell.borrow_mut().as_mut() {
                events.push((kind, path.to_owned()));
            }
        });
    }
    fn start() {
        EVENTS.with(|cell| assert!(cell.replace(Some(Vec::new())).is_none()));
    }
    fn stop() -> Events {
        EVENTS.with(|cell| cell.take().unwrap())
    }

    fn result<T: serde::Serialize>(v: anyhow::Result<T>) -> Value {
        json!(v.map_err(|e| format!("{e:#}")))
    }
    fn config(v: anyhow::Result<AppConfig>) -> Value {
        result(v.map(|c| {
            let s = &c.model_source;
            json!([
                c,
                s.catalogue_writable,
                s.choice,
                s.resolved_choice,
                s.choice_writable,
                c.behavior_source.writable,
                s.roles
                    .iter()
                    .map(|r| json!([r.name, r.model, r.editable, r.child_choice, r.description]))
                    .collect::<Vec<_>>()
            ])
        }))
    }
    fn root_doc() -> Value {
        json!({"model":"alpha","models":{"alpha":{"provider":"fake","model":"large"},"beta":{"provider":"fake","model":"small"}},
          "components":{"shared":{"command":"fixture","exports":{"model":{"fake":{}}}}},
          "agent_control":{"roles":[{"name":"one/two~","description":"root child","config":{
            "agent_control":{"roles":[{"name":"leaf","description":"second","config":{}}]}}}]}
        })
    }
    fn write(path: &Path, doc: Value) {
        fs::write(path, serde_json::to_vec(&doc).unwrap()).unwrap();
    }
    fn setup(dir: &Path, n: usize) -> (PathBuf, PathBuf) {
        let root = dir.join("root.json");
        let base = dir.join("base.json");
        let profile = dir.join("profile.toml");
        let pack = dir.join("pack");
        let alias = dir.join("alias.json");
        let missing = dir.join("later.json");
        let rules = dir.join("rules.md");
        let mut doc = root_doc();
        write(&base, doc.clone());
        write(&root, json!({"include":"base.json"}));
        fs::create_dir(&pack).unwrap();
        write(
            &pack.join("a.json"),
            json!({"model":"alpha","models":doc["models"]}),
        );
        fs::write(pack.join("z.toml"), "model='beta'").unwrap();
        fs::write(pack.join("junk.txt"), "broken {").unwrap();
        symlink(&missing, pack.join("ignored.json")).unwrap();
        let mut entry = root.clone();
        let mut signal = root.clone();
        match n {
            0 => write(&root, doc),
            1 => {
                fs::write(&profile, toml::to_string(&doc).unwrap()).unwrap();
                entry = profile.clone();
                signal = profile;
            }
            2 => {
                symlink(&root, &alias).unwrap();
                entry = alias;
                signal = base;
            }
            3 => {
                symlink(&root, &profile).unwrap();
                entry = profile;
                signal = base;
            }
            4 => {
                fs::write(&profile, "include='base.json'").unwrap();
                symlink(&profile, &alias).unwrap();
                entry = alias;
                signal = profile;
            }
            5 => {
                entry = missing.clone();
                signal = missing;
            }
            6 => {
                write(&root, json!({"include":"later.json"}));
                signal = missing;
            }
            7 => fs::write(&root, b"{").unwrap(),
            8 => {
                fs::write(&profile, b"[").unwrap();
                entry = profile.clone();
                signal = profile;
            }
            9 => write(&root, json!({"schema_version":22})),
            10 => {
                write(&base, json!({"schema_version":42}));
                write(&root, json!({"schema_version":1,"include":"base.json"}));
                signal = base;
            }
            11 => write(&root, json!({"include":"root.json"})),
            12 => {
                write(&base, json!({"include":"root.json"}));
                signal = base;
            }
            13 => {
                symlink(&root, &alias).unwrap();
                write(&root, json!({"include":"alias.json"}));
            }
            14 => {
                write(&root, json!({"include":["base.json","base.json"]}));
                signal = base;
            }
            15 => write(&root, json!({"include":["base.json",42]})),
            16 => {
                entry = pack.clone();
                signal = pack.join("a.json");
            }
            17 => {
                entry = pack.clone();
                signal = pack.join("config-builder.toml");
                fs::write(&signal, "model='alpha'").unwrap();
            }
            18 => {
                write(&root, json!({"include":"pack"}));
                signal = pack.join("z.toml");
            }
            19 => {
                entry = pack.clone();
                signal = pack.join("b.toml");
                fs::write(&signal, "schema_version=44").unwrap();
            }
            20 => {
                write(&root, json!({"include":"pack/../base.json"}));
                signal = base;
            }
            21 | 22 => {
                write(
                    &root,
                    json!({"instructions":[{"kind":"System","priority":100,"file":"rules.md"}]}),
                );
                signal = rules;
                if n == 21 {
                    fs::write(&signal, b"instructions").unwrap();
                }
            }
            23 => {
                doc["model"] = json!("unknown");
                write(&root, doc);
            }
            24 => {
                let other = doc["agent_control"]["roles"][0].clone();
                doc["agent_control"]["roles"]
                    .as_array_mut()
                    .unwrap()
                    .push(other);
                write(&root, doc);
            }
            25 => {
                doc["agent_control"]["roles"][0]["config"]["model"] = json!("beta");
                write(&root, doc);
            }
            26 => fs::write(&root, [0xff, 0xfe]).unwrap(),
            27 => {
                doc["agent_control"]["roles"][0]["config"] = json!("external.toml");
                write(&root, doc);
            }
            28 => {
                write(
                    &root,
                    json!({"include":"base.json","components":doc["components"]}),
                );
                signal = base;
            }
            29 => {
                entry = dir.join("hash#fragment.json");
                signal = entry.clone();
                write(&entry, doc);
            }
            30 => {
                write(
                    &root,
                    json!({"providers":doc["models"],"active_provider":"alpha"}),
                );
            }
            31 => {
                signal = pack.join("config-builder.toml");
                fs::write(&signal, "model='alpha'").unwrap();
                symlink(&pack, &alias).unwrap();
                entry = alias;
            }
            _ => unreachable!(),
        }
        (entry, signal)
    }

    fn bytes(dir: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
        let mut out = BTreeMap::new();
        for item in fs::read_dir(dir).unwrap() {
            let item = item.unwrap();
            if item.file_type().unwrap().is_file() {
                out.insert(item.path(), fs::read(item.path()).unwrap());
            } else if item.file_type().unwrap().is_dir() {
                out.extend(bytes(&item.path()));
            }
        }
        out
    }

    fn selected(file: &Path, d: usize) -> PathBuf {
        let mut p = file.to_path_buf();
        for role in ["one/two~", "leaf"].into_iter().take(d) {
            p = config_reference(&p, role).unwrap();
        }
        p
    }

    fn replace(path: &Path, payload: &[u8]) {
        let next = path.with_extension("replacement");
        fs::write(&next, payload).unwrap();
        fs::rename(next, path).unwrap();
    }

    #[tokio::test]
    async fn load_matrix() {
        let mut trace = fs::File::create(std::env::var("ARCH147_TRACE").unwrap()).unwrap();
        let mut lines = 0usize;
        let mut emit = |dir: &Path, row: Value| {
            let line = serde_json::to_string(&row)
                .unwrap()
                .replace(dir.to_str().unwrap(), "<DIR>");
            writeln!(trace, "{line}").unwrap();
            lines += 1;
        };
        let edit = ModelSourceEdits {
            selected: Some(Some("beta".into())),
            ..Default::default()
        };
        for n in 0..32 {
            let tmp = tempfile::tempdir().unwrap();
            let dir = tmp.path();
            let (entry, signal) = setup(dir, n);
            let before = bytes(dir);
            let mut initial = ConfigInputs::watching();
            for d in 0..3 {
                let path = selected(&entry, d);
                let mut ordinary = Value::Null;
                for route in ["load", "watch", "preview", "key", "remove"] {
                    let mut watched = ConfigInputs::watching();
                    start();
                    let response = match route {
                        "load" => config(AppConfig::load(Some(&path)).await),
                        "watch" => {
                            config(AppConfig::load_observed(Some(&path), &mut watched).await)
                        }
                        "preview" => config(
                            AppConfig::load_with_settings_edits(&path, Some(&edit), None).await,
                        ),
                        "key" => result(AppConfig::inherited_model_choice_key(&path)),
                        "remove" => result(AppConfig::ensure_local_model_connection(&path, "fake")),
                        _ => unreachable!(),
                    };
                    let observed = stop();
                    let fresh = if route == "watch" {
                        assert_eq!(ordinary, response);
                        assert!(watched.is_current());
                        let observed_keys = watched
                            .files
                            .as_ref()
                            .unwrap()
                            .keys()
                            .cloned()
                            .collect::<Vec<_>>();
                        if d == 0 {
                            initial = watched;
                        }
                        json!(observed_keys)
                    } else {
                        if route == "load" {
                            ordinary = response.clone();
                        }
                        Value::Null
                    };
                    emit(dir, json!([route, n, d, observed, fresh, response]));
                }
            }
            assert_eq!(bytes(dir), before);
            assert!(initial.is_current());
            // Atomic replacement, even with the same bytes, changes file identity on Linux.
            let payload = fs::read(&signal).unwrap_or_else(|_| b"{}".to_vec());
            replace(&signal, &payload);
            let still_current = initial.is_current();
            let mut retry = ConfigInputs::watching();
            start();
            let out = config(AppConfig::load_observed(Some(&entry), &mut retry).await);
            let events = stop();
            assert!(retry.is_current());
            emit(dir, json!(["refresh", n, still_current, events, out]));
        }

        for (name, body) in [
            ("version", br#"{"schema_version":777}"#.as_slice()),
            ("syntax", b"{"),
            (
                "new",
                br#"{"models":{"other":{"provider":"fake","model":"different"}},"model":"other"}"#,
            ),
        ] {
            for route in ["watch", "preview"] {
                let tmp = tempfile::tempdir().unwrap();
                let dir = tmp.path();
                let path = dir.join("root.json");
                let gate = dir.join("gate.json");
                assert!(
                    std::process::Command::new("mkfifo")
                        .arg(&gate)
                        .status()
                        .unwrap()
                        .success()
                );
                write(
                    &path,
                    json!({"include":"gate.json","model":"alpha","models":root_doc()["models"]}),
                );
                let writer = std::thread::spawn({
                    let path = path.clone();
                    let gate = gate.clone();
                    move || {
                        let mut pipe = fs::OpenOptions::new().write(true).open(&gate).unwrap();
                        replace(&path, body);
                        pipe.write_all(b"{}").unwrap();
                    }
                });
                let mut seen = ConfigInputs::watching();
                start();
                let value = if route == "watch" {
                    AppConfig::load_observed(Some(&path), &mut seen).await
                } else {
                    AppConfig::load_with_settings_edits(&path, Some(&edit), None).await
                };
                let events = stop();
                writer.join().unwrap();
                if route == "watch" {
                    assert!(!seen.is_current());
                }
                assert_eq!(fs::read(&path).unwrap(), body);
                let mut retry = ConfigInputs::watching();
                start();
                let last = AppConfig::load_observed(Some(&path), &mut retry).await;
                let second = stop();
                assert!(retry.is_current());
                emit(
                    dir,
                    json!([
                        "swap",
                        name,
                        route,
                        events,
                        config(value),
                        second,
                        config(last)
                    ]),
                );
            }
        }
        assert_eq!(lines, 518);
    }
}
