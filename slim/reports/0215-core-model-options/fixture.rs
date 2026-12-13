//! Synthetic, synchronous A/B fixture. No network, workers, storage writes, or model calls.
#![allow(dead_code)]
use anyhow::{Result, anyhow};
use proteus_contracts::{
    app_protocol::settings::{SessionSetting, SessionSettingChoice, SessionSettingControl},
    contracts::{self, MODEL_SESSION_OPTIONS_KEY, ModelSessionOption},
    domain::{self, ModelRef},
    model_standard::CanonicalModelRequest,
};
use serde_json::{Value, json};
use std::{
    collections::BTreeMap,
    future::Future,
    sync::atomic::{AtomicUsize, Ordering},
    task::{Context, Poll, Waker},
};

mod json_size;
mod core {
    use super::*;
    pub mod model_session_options;
    pub struct Document {
        pub value: Value,
        pub etag: String,
    }
    pub struct SessionStore {
        pub reads: AtomicUsize,
        pub document: Option<Value>,
        pub fail: bool,
    }
    impl SessionStore {
        pub async fn read_metadata_document(&self, key: &str) -> Result<Option<Document>> {
            assert_eq!(key, "provider-options.json");
            self.reads.fetch_add(1, Ordering::SeqCst);
            anyhow::ensure!(!self.fail, "offline fixture");
            Ok(self.document.clone().map(|value| Document {
                value,
                etag: "fixture-v1".to_string(),
            }))
        }
        pub async fn compare_exchange_metadata(
            &self,
            _: String,
            _: Option<String>,
            _: Option<Value>,
        ) -> Result<Option<Document>> {
            panic!("projection must never write")
        }
    }
}

mod config {
    use anyhow::Result;
    use proteus_contracts::domain::{ModelRef, ReasoningConfig};
    use serde::{Deserialize, Serialize};
    include!("profiles.rs");
}
use crate::core::SessionStore;

struct RuntimeRegistry {
    schema: Vec<ModelSessionOption>,
    calls: AtomicUsize,
    expected: Option<ModelRef>,
}
impl RuntimeRegistry {
    fn model_session_options(&self, model: &ModelRef) -> Result<Vec<ModelSessionOption>> {
        assert_eq!(Some(model), self.expected.as_ref());
        self.calls.fetch_add(1, Ordering::SeqCst);
        // In production this check happens on ProcessModel descriptor admission.
        contracts::validate_model_session_options(&self.schema)?;
        Ok(self.schema.clone())
    }
}
include!("ui.rs");

struct Binding {
    model_options: Option<(ModelRef, BTreeMap<String, String>)>,
}
impl Binding {
    include!("binding.rs");
}
struct Runtime {
    registry: RuntimeRegistry,
}
struct Snapshot {
    runtime: Runtime,
    model_ref: Option<ModelRef>,
}
struct Session {
    session_store: Option<SessionStore>,
}
struct Harness {
    session: Session,
}
impl Harness {
    include!("consumer.rs");
}

fn ready<F: Future + Send>(future: F) -> F::Output {
    let mut future = std::pin::pin!(future);
    let mut cx = Context::from_waker(Waker::noop());
    let Poll::Ready(result) = future.as_mut().poll(&mut cx) else {
        panic!("fixture unexpectedly blocked")
    };
    result
}

fn profile(stream: bool) -> ModelRef {
    let profile: config::ProviderProfileConfig = serde_json::from_value(json!({
        "provider":"P","model":"same","stream":stream,
        "reasoning_efforts":(if stream {vec!["high"]} else {vec!["low"]})
    }))
    .unwrap();
    profile.to_model_config().unwrap().model_ref()
}
fn option(id: &str, def: &str) -> ModelSessionOption {
    ModelSessionOption {
        id: id.into(),
        name: format!("Mode {id}"),
        default: def.into(),
        choices: ["base", "extra"]
            .into_iter()
            .map(|v| SessionSettingChoice {
                value: v.into(),
                name: format!("名 {v}"),
                description: Some(format!("note {v}")),
            })
            .collect(),
    }
}
fn boundary(size: usize) -> Value {
    let mut doc = json!([[profile(true),{"zeta":"extra","retired":""}]]);
    let padding = size - serde_json::to_vec(&doc).unwrap().len();
    doc[0][1]["retired"] = Value::String("x".repeat(padding));
    assert_eq!(crate::json_size::encoded_len(&doc, usize::MAX), Some(size));
    doc
}
#[derive(Clone, Copy)]
enum Expected {
    Values(&'static str, &'static str),
    NoOptions,
    Error(&'static str),
}

fn check(case: &str, document: Option<Value>, expected: Expected) {
    let mut schema = vec![option("zeta", "base"), option("alpha", "extra")];
    match case {
        "empty" => schema.clear(),
        "dup-schema" => schema.push(option("zeta", "extra")),
        _ => {}
    }
    let model = (case != "no-model").then(|| profile(case != "alias-b"));
    let snapshot = Snapshot {
        runtime: Runtime {
            registry: RuntimeRegistry {
                schema,
                calls: AtomicUsize::new(0),
                expected: model.clone(),
            },
        },
        model_ref: model.clone(),
    };
    let harness = Harness {
        session: Session {
            session_store: (case != "no-store").then_some(SessionStore {
                reads: AtomicUsize::new(0),
                document,
                fail: matches!(case, "empty" | "no-model" | "offline" | "dup-schema"),
            }),
        },
    };
    let registry = &snapshot.runtime.registry;
    let store = harness.session.session_store.as_ref();
    let ui = ready(provider_settings(store, registry, model.as_ref()));
    let bound = ready(harness.bound(&snapshot));
    let projects = if model.is_some() && store.is_some() {
        2
    } else {
        0
    };
    assert_eq!(registry.calls.load(Ordering::SeqCst), projects);
    let reads = store.map_or(0, |s| s.reads.load(Ordering::SeqCst));
    assert_eq!(
        reads,
        if matches!(case, "dup-schema" | "empty") {
            0
        } else {
            projects
        }
    );
    if let Expected::Error(fragment) = expected {
        let Err(a) = ui else {
            panic!("{case}: missing UI error")
        };
        let Err(b) = bound else {
            panic!("{case}: missing execution error")
        };
        let message = format!("{a:#}");
        assert_eq!(message, format!("{b:#}"));
        assert!(message.contains(fragment), "{case}: {message}");
        println!("{}", json!([case, reads, message]));
        return;
    }
    let ui = ui.unwrap();
    let bound = bound.unwrap();
    let expected_wire = match expected {
        Expected::Values(z, a) => {
            assert_eq!(ui.len(), 2);
            for (idx, (id, value)) in [("zeta", z), ("alpha", a)].into_iter().enumerate() {
                let row = &ui[idx];
                assert_eq!(row.id, format!("model/P/{id}"));
                assert_eq!(row.category.as_deref(), Some("model_option"));
                assert_eq!(row.name, format!("Mode {id}"));
                assert_eq!(option_name(model.as_ref().unwrap(), &row.id), Some(id));
                assert_eq!(option_name(&ModelRef::new("other", "same"), &row.id), None);
                let SessionSettingControl::Select {
                    value: actual,
                    options,
                } = &row.control
                else {
                    panic!("select required")
                };
                assert_eq!(actual, value);
                assert_eq!(options, &registry.schema[idx].choices);
            }
            let (owner, values) = bound.model_options.as_ref().unwrap();
            assert_eq!(owner, model.as_ref().unwrap());
            assert_eq!(
                values.keys().map(String::as_str).collect::<Vec<_>>(),
                ["alpha", "zeta"]
            );
            let wire = json!({"alpha":a,"zeta":z});
            assert_eq!(serde_json::to_value(values).unwrap(), wire);
            Some(wire)
        }
        Expected::NoOptions => {
            assert!(ui.is_empty() && bound.model_options.is_none());
            None
        }
        Expected::Error(_) => unreachable!(),
    };
    let mut rows = Vec::new();
    for dest in [
        profile(false),
        ModelRef::new("other", "same"),
        ModelRef::new("P", "different"),
    ] {
        let same = Some(&dest) == model.as_ref();
        let mut request = CanonicalModelRequest::new(dest, vec![]);
        request.metadata = json!({"keep":42,"proteus/model_session_options":{"old":"old"}});
        bound.bind_request(&mut request).unwrap();
        assert_eq!(request.metadata["keep"], 42);
        assert_eq!(
            request.metadata.get(MODEL_SESSION_OPTIONS_KEY),
            if same { expected_wire.as_ref() } else { None }
        );
        rows.push(request.metadata);
    }
    println!("{}", json!([case, reads, ui, bound.model_options, rows]));
}
fn main() {
    use Expected::*;
    let first = profile(true);
    assert_eq!(first, profile(false));
    let chosen = json!([[first,{"alpha":"base","zeta":"extra","retired":"obsolete"}]]);
    let defaults = Values("base", "extra");
    let changed = Values("extra", "base");
    check("default", None, defaults);
    check("alias-a", Some(chosen.clone()), changed);
    check("alias-b", Some(chosen.clone()), changed);
    check(
        "retired",
        Some(json!([[first,{"zeta":"old","alpha":"base","old":"extra"}]])),
        Values("base", "base"),
    );
    check(
        "first",
        Some(json!([
            [ModelRef::new("other","same"),{"alpha":"base"}],
            [ModelRef::new("P","different"),{"zeta":"base"}],
            [first,{"zeta":"extra"}],
            [first,{"zeta":"base","alpha":"base"}]
        ])),
        Values("extra", "extra"),
    );
    check(
        "empty-first",
        Some(json!([[first,{}],[first,{"zeta":"extra"}]])),
        defaults,
    );
    check(
        "foreign",
        Some(
            json!([[ModelRef::new("other","same"),{"zeta":"extra"}],[ModelRef::new("P","different"),{"alpha":"base"}]]),
        ),
        defaults,
    );
    check("empty", Some(chosen.clone()), NoOptions);
    check("no-store", Some(chosen.clone()), NoOptions);
    check("no-model", Some(chosen), NoOptions);
    check(
        "dup-schema",
        None,
        Error("invalid or duplicate model session option id"),
    );
    check("offline", None, Error("offline fixture"));
    check(
        "shape",
        Some(json!([[first,{"alpha":4}]])),
        Error("invalid type"),
    );
    check("limit", Some(boundary(16384)), Values("extra", "extra"));
    check(
        "over",
        Some(boundary(16385)),
        Error("model session options exceed their size limit"),
    );
}
