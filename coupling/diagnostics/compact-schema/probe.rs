#![allow(dead_code)]
use proteus_contracts::{domain, model_standard};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};
struct Counter;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
#[global_allocator]
static A: Counter = Counter;
fn allocation(n: usize) {
    if ACTIVE.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(n, Relaxed);
    }
}
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        allocation(l.size());
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        allocation(l.size());
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        allocation(n);
        unsafe { System.realloc(p, l, n) }
    }
}
fn measured<T>(f: impl FnOnce() -> T) -> (T, usize, usize) {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let result = std::hint::black_box(f());
    ACTIVE.store(false, Relaxed);
    (result, CALLS.load(Relaxed), BYTES.load(Relaxed))
}
mod adapters {
    mod context_render {
        include!("model/model-pack/src/adapters/context_render.rs");
    }
    mod images {
        include!("model/model-pack/src/adapters/images.rs");
    }
    pub(super) mod openai {
        // Load the production files explicitly, preserving their visibility boundaries.
        mod hosted_tools {
            include!("model/model-pack/src/adapters/openai/hosted_tools.rs");
        }
        mod model_profile {
            include!("model/model-pack/src/adapters/openai/model_profile.rs");
        }
        mod compaction {
            include!("compaction_body.rs");
        }
        use compaction::default_support as default_compaction_support;
        include!("prompt_cache.rs");
        mod before {
            include!("original.rs");
        }
        mod after {
            include!("model/model-pack/src/adapters/openai/request.rs");
        }
        pub(crate) fn matrix() {
            use crate::domain::{ModelRef, ResponseFormat};
            use crate::model_standard::{
                CanonicalMessage, CanonicalModelRequest, MessageRole, ModelOperation,
            };
            use serde_json::{Value, json};
            let mut count = 0;
            for support in [false, true] {
                for verbose in [false, true] {
                    for with_metadata in [false, true] {
                        let mut config = json!({"capabilities":{"supports_compaction":support}});
                        if verbose {
                            config["support_verbosity"] = true.into();
                            config["verbosity"] = "high".into();
                        }
                        if with_metadata {
                            config["service_tier"] = "default".into();
                        }
                        let profile =
                            model_profile::OpenAiModelProfile::from_provider_config(&config)
                                .unwrap();
                        for op in [ModelOperation::Complete, ModelOperation::Compact] {
                            for format in [
                                ResponseFormat::Text,
                                ResponseFormat::Json,
                                ResponseFormat::JsonSchema {
                                    name: "fixture".into(),
                                    schema: json!({"description":"α","nested":[1,null]}),
                                    strict: true,
                                },
                                ResponseFormat::JsonSchema {
                                    name: String::new(),
                                    schema: Value::Null,
                                    strict: false,
                                },
                                ResponseFormat::JsonSchema {
                                    name: "fixture".into(),
                                    schema: json!({"description":"a".repeat(1_048_576)}),
                                    strict: false,
                                },
                            ] {
                                let mut req = CanonicalModelRequest::new(
                                    ModelRef::new("fixture", "fixture"),
                                    vec![CanonicalMessage::text(MessageRole::User, "hello")],
                                )
                                .with_operation(op);
                                req.response_format = format;
                                if with_metadata {
                                    req.reasoning.summary = true;
                                    req.client_metadata.insert("fixture".into(), "order".into());
                                }
                                let render = |r: anyhow::Result<Value>| {
                                    r.map(|v| serde_json::to_vec(&v).unwrap())
                                        .map_err(|e| e.to_string())
                                };
                                let cache = OpenAiPromptCacheConfig::default();
                                let (a, ac, ab) = crate::measured(|| {
                                    before::to_openai_request_with_cache(&req, &cache, &profile)
                                });
                                let (b, bc, bb) = crate::measured(|| {
                                    after::to_openai_request_with_cache(&req, &cache, &profile)
                                });
                                let is_large = matches!(&req.response_format,ResponseFormat::JsonSchema{schema,..} if schema["description"].as_str().is_some_and(|s|s.len()>1_000_000));
                                let ok = a.is_ok();
                                if support && op == ModelOperation::Compact && is_large {
                                    assert!(ab >= bb + 1_048_576);
                                    if !verbose && !with_metadata {
                                        println!(
                                            "Compact, 1-MiB schema value: calls {ac} -> {bc}, bytes requested {ab} -> {bb}"
                                        );
                                    }
                                } else if op == ModelOperation::Complete {
                                    assert_eq!((ac, ab), (bc, bb));
                                }
                                assert_eq!(render(a), render(b));
                                assert_eq!(ok, support || op == ModelOperation::Complete);
                                count += 1;
                            }
                        }
                    }
                }
            }
            println!(
                "{count} exact A/B results: byte-identical JSON and identical errors; allocator traffic not RSS or network."
            );
        }
    }
}
fn main() {
    adapters::openai::matrix()
}
