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
    mod anthropic {
        use serde_json::Value;
        include!("anthropic_cache.rs");
        include!("anthropic_discriminator.rs");
        mod request {
            include!("model/model-pack/src/adapters/anthropic/request.rs");
        }
        use request::{to_anthropic_request, to_anthropic_request_with_cache};
        #[cfg(test)]
        mod stock {
            use super::*;
            use crate::domain::ModelRef;
            use crate::model_standard::{
                CanonicalMessage, CanonicalModelRequest, InstructionBlock, InstructionKind,
                MessageRole,
            };
            use serde_json::json;
            include!("stock_anthropic.rs");
        }

        pub(super) fn fixture(
            request: &crate::model_standard::CanonicalModelRequest,
        ) -> anyhow::Result<Value> {
            let cache = AnthropicPromptCacheConfig {
                enabled: true,
                ttl: Some("1h".into()),
            };
            to_anthropic_request_with_cache(request, &cache)
        }
    }
    mod openai {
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
        include!("openai_cache.rs");
        mod request {
            include!("model/model-pack/src/adapters/openai/request.rs");
        }

        use request::to_openai_request;
        #[cfg(test)]
        mod stock {
            use super::*;
            use crate::domain::ModelRef;
            use crate::model_standard::{
                CanonicalMessage, CanonicalModelRequest, ContentPart, InstructionBlock,
                InstructionKind, MessageRole,
            };
            include!("stock_openai.rs");
        }

        pub(super) fn fixture(
            request: &crate::model_standard::CanonicalModelRequest,
        ) -> anyhow::Result<serde_json::Value> {
            to_openai_request(request)
        }
    }
    #[cfg(test)]
    mod prefix_probe {
        include!("prefix_probe.rs");
    }
}
