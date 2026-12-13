use super::*;
use proteus_contracts::contracts::ExecutionAttribution;
use proteus_contracts::domain::new_execution_id;
use proteus_contracts::process_module::{ContextBuilderModuleHost, ProcessModuleResult};
use std::sync::Mutex;

#[derive(Default)]
struct Host(Mutex<Vec<Value>>);
impl ContextBuilderModuleHost for Host {
    fn context_provider_json(&self, _: String, _: String) -> ProcessModuleResult<String> {
        panic!("typed fixture")
    }
    fn context_provider_chunks(
        &self,
        q: ProcessContextProviderInput,
    ) -> ProcessModuleResult<Vec<ContextChunk>> {
        let mut trace = self.0.lock().unwrap();
        trace.push(serde_json::to_value(&q).unwrap());
        let n = trace.len();
        if q.provider_id == "failure" {
            return Err(ProcessModuleError::new("fixture provider unavailable"));
        }
        Ok(vec![
            ContextChunk::new(q.provider_id, format!("Пример {n}"))
                .with_metadata(json!({"context_profile":"prior","n":n})),
        ])
    }
}

fn config_view(id: &str, c: Value) -> Result<String, String> {
    macro_rules! parse {
        ($t:ty) => {
            config_or_default::<$t>(c)
                .map(|x| serde_json::to_string(&x).unwrap())
                .map_err(|e| e.to_string())
        };
    }
    match id {
        "simple" => parse!(SimpleContextConfig),
        "repo_aware" => parse!(RepoAwareContextConfig),
        "codex_context" => parse!(CodexContextConfig),
        _ => panic!(),
    }
}

fn invoke(id: &str, config: Option<&Value>) -> (Result<String, String>, Vec<Value>) {
    let module: &dyn ContextBuilderModule = match id {
        "simple" => &SimpleContextBuilderModule,
        "repo_aware" => &RepoAwareContextBuilderModule,
        "codex_context" => &CodexContextBuilderModule,
        _ => panic!(),
    };
    let task = AgentTask::new("lookup Widget alpha Context Привет", "fixture".into());
    let attribution = ExecutionAttribution::detached(new_execution_id());
    let mut doc = json!({"task":task,"attribution":attribution});
    if let Some(c) = config {
        doc["config"] = c.clone();
    }
    let mut host = Host::default();
    let result = module
        .build_json(doc.to_string(), &mut host)
        .map_err(|e| e.message);
    if let Ok(b) = &result {
        let b: ContextBundle = serde_json::from_str(b).unwrap();
        assert_eq!(b.token_estimate, Some(token_estimate(&b.chunks)));
        if id == "simple" {
            assert!(b.summary.is_none());
        } else {
            assert!(b.summary.as_ref().unwrap().starts_with(id));
        }
    }
    (result, host.0.into_inner().unwrap())
}
fn print_row(kind: &str, id: &str, n: usize, result: Value) {
    println!("ARCH60|{kind}|{id}|{n}|{result}");
}
#[test]
fn exact_entrypoint_and_schema() {
    std::fs::create_dir("fixture").unwrap();
    std::fs::create_dir("fixture/src").unwrap();
    std::fs::write("fixture/Cargo.toml", "[package]\nname='fixture'").unwrap();
    std::fs::write("fixture/README.md", "Привет").unwrap();
    std::fs::write("fixture/src/work.rs", "// fixture").unwrap();

    assert!(config_schema("not-a-profile").fields.is_empty());
    for (id, field_count, search, bytes) in [
        ("simple", 3, 50, 0),
        ("repo_aware", 12, 50, 32000),
        ("codex_context", 14, 40, 60000),
    ] {
        let s = config_schema(id);
        s.validate().unwrap();
        let default_wire = config_view(id, Value::Null).unwrap();
        let defaults: Value = serde_json::from_str(&default_wire).unwrap();
        assert_eq!(s.fields.len(), field_count);
        assert_eq!(defaults.as_object().unwrap().len(), field_count);
        assert_eq!(defaults["max_search_results"], search);
        assert_eq!(defaults.get("search_provider"), Some(&Value::Null));
        assert_eq!(defaults.get("memory_provider"), Some(&Value::Null));
        if id != "simple" {
            assert_eq!(defaults["max_context_bytes"], bytes);
            assert_eq!(defaults["memory_limit"], 5);
            if id == "repo_aware" {
                assert_eq!(
                    defaults["providers"],
                    json!([
                        "project_instructions",
                        "manifest",
                        "git_status",
                        "repo_tree",
                        "memory",
                        "search"
                    ])
                );
                assert!(
                    defaults.get("git_diff_max_bytes").is_none()
                        && defaults.get("project_doc_max_bytes").is_none()
                );
            } else {
                assert_eq!(
                    defaults["providers"],
                    json!([
                        "project_instructions",
                        "environment",
                        "git_status",
                        "git_diff",
                        "repo_tree",
                        "manifest",
                        "search"
                    ])
                );
                assert_eq!(defaults["project_doc_max_bytes"], 32768);
                assert_eq!(defaults["git_diff_max_bytes"], 16000);
            }
        }
        let mut known = std::collections::BTreeSet::new();
        for f in &s.fields {
            assert!(known.insert(f.key.to_owned()));
            assert!(defaults.get(&f.key).is_some());
            assert_eq!(
                f.default.as_ref(),
                defaults.get(&f.key).filter(|v| !v.is_null())
            );
        }
        print_row(
            "schema",
            id,
            0,
            json!([serde_json::to_string(&s).unwrap(), default_wire]),
        );
        let mut cases: Vec<Option<Value>> = vec![
            None,
            Some(Value::Null),
            Some(json!({})),
            Some(defaults.clone()),
            Some(json!({"memory_provider":null,"search_provider":null})),
            Some(
                json!({"memory_provider":"remember","search_provider":"index","max_search_results":2}),
            ),
            Some(
                json!({"memory_provider":"failure","search_provider":"index","max_search_results":0}),
            ),
            Some(json!({"search_provider":"failure","max_search_results":1})),
            Some(json!({"typo":true,"max_search_results":1})),
            Some(json!("profile")),
            Some(json!(false)),
            Some(json!(42)),
            Some(json!([])),
            Some(json!([null, null])),
            Some(json!([false])),
            Some(json!({"providers":["a","a","б"],"max_context_bytes":120})),
            Some(json!({"providers":["a","failure","b"]})),
            Some(
                json!({"providers":["memory","search","search"],"memory_provider":"m","search_provider":"s","max_search_results":2}),
            ),
            Some(
                json!({"providers":["external","manifest","repo_tree"],"max_context_bytes":1,"max_bytes_per_file":3}),
            ),
            Some(json!({"project_doc_max_bytes":0,"git_diff_max_bytes":0,"providers":[]})),
            Some(
                json!({"providers":["search","memory"],"search_provider":"s","memory_provider":"m","max_search_results":0,"memory_limit":0}),
            ),
            Some(
                json!({"providers":[],"manifest_files":[],"project_instruction_files":[],"repo_tree_skip_entries":[]}),
            ),
            Some(json!({"providers":null,"max_context_bytes":"bad"})),
            Some(
                serde_json::from_str(r#"{"max_search_results":null,"max_search_results":0}"#)
                    .unwrap(),
            ),
            Some(
                serde_json::from_str(r#"{"max_search_results":0,"max_search_results":null}"#)
                    .unwrap(),
            ),
        ];
        let fixed = cases.len();
        for key in defaults.as_object().unwrap().keys() {
            for v in [
                json!(null),
                json!(0),
                json!(3),
                json!(-1),
                json!(true),
                json!(1.25),
                json!("fixture_provider"),
                json!([]),
                json!(["one", "two", "one"]),
                json!([null]),
                json!({}),
            ] {
                let mut entry = if id == "simple" {
                    json!({})
                } else {
                    json!({"providers":[]})
                };
                entry[key] = v.clone();
                let trial = config_view(id, entry.clone());
                let sample = &defaults[key];
                let valid = if sample.is_null() {
                    v.is_null() || v.is_string()
                } else if sample.is_array() {
                    v.as_array().is_some_and(|a| a.iter().all(Value::is_string))
                } else {
                    v.is_u64()
                };
                assert_eq!(trial.is_ok(), valid, "{id} {entry} {trial:?}");
                if let Ok(wire) = trial {
                    let mut want = defaults.clone();
                    for (k, v) in entry.as_object().unwrap() {
                        want[k] = v.clone();
                    }
                    assert_eq!(serde_json::from_str::<Value>(&wire).unwrap(), want);
                }
                cases.push(Some(entry));
            }
        }
        assert_eq!(cases.len(), fixed + field_count * 11);
        let initial = invoke(id, None);
        assert!(
            initial.0.is_ok() && initial.1.is_empty(),
            "{id} {initial:?}"
        );
        for (n, item) in cases.into_iter().enumerate() {
            let result = config_view(id, item.clone().unwrap_or(Value::Null));
            let pair = invoke(id, item.as_ref());
            if n < 5 {
                assert_eq!(result.as_ref().unwrap(), &default_wire);
                assert_eq!(pair, initial);
            }
            if let Err(e) = &result {
                assert_eq!(pair.0.as_ref().unwrap_err(), e);
                assert!(pair.1.is_empty());
            }
            if n == 8 {
                assert!(result.as_ref().unwrap_err().contains("unknown field"));
            }
            if n == 15 && id != "simple" {
                assert_eq!(
                    pair.1
                        .iter()
                        .map(|v| v["provider_id"].as_str().unwrap())
                        .collect::<Vec<_>>(),
                    ["a", "a", "б"]
                );
            }
            if n == 16 && id != "simple" {
                assert_eq!(pair.0.as_ref().unwrap_err(), "fixture provider unavailable");
                assert_eq!(pair.1.len(), 2);
            }
            if n == 19 {
                assert_eq!(result.is_ok(), id == "codex_context");
            }
            if n == 23 {
                assert_eq!(
                    serde_json::from_str::<Value>(result.as_ref().unwrap()).unwrap()["max_search_results"],
                    0
                );
            }
            if n == 24 {
                assert!(result.is_err());
            }
            print_row(
                "case",
                id,
                n,
                json!([item.is_some(), item, result, pair.0, pair.1]),
            );
        }
    }
}
