#![allow(dead_code)]
use proteus_contracts::{domain, model_standard};
use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed}};
struct Counter;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
#[global_allocator]
static A: Counter = Counter;
fn change(old:usize,new:usize,request:bool) {
    let live = if new >= old {
        LIVE.fetch_add(new-old, Relaxed) + new-old
    } else {
        LIVE.fetch_sub(old-new, Relaxed) - (old-new)
    };
    if ACTIVE.load(Relaxed) && request {
        CALLS.fetch_add(1,Relaxed);
        BYTES.fetch_add(new,Relaxed);
        PEAK.fetch_max(live,Relaxed);
    }
}
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self,l:Layout)->*mut u8 {
        let p=unsafe{System.alloc(l)};
        if !p.is_null(){change(0,l.size(),true);}
        p
    }
    unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8 {
        let p=unsafe{System.alloc_zeroed(l)};
        if !p.is_null(){change(0,l.size(),true);}
        p
    }
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {
        let p=unsafe{System.realloc(p,l,n)};
        if !p.is_null(){change(l.size(),n,true);}
        p
    }
    unsafe fn dealloc(&self,p:*mut u8,l:Layout) {
        change(l.size(),0,false);
        unsafe{System.dealloc(p,l);}
    }
}
mod adapters {
    include!("counter.rs");
    #[path = "."]
    mod anth {
        include!("model/model-pack/src/adapters/anthropic/discriminator.rs");
        #[path = "model/model-pack/src/adapters/anthropic/errors.rs"]
        mod errors;
        #[path = "model/model-pack/src/adapters/anthropic/response.rs"]
        mod response;
        #[path = "model/model-pack/src/adapters/anthropic/sanitize.rs"]
        mod sanitize;
        #[path = "model/model-pack/src/adapters/anthropic/stream.rs"]
        mod stream;
        #[path = "model/model-pack/src/adapters/anthropic/usage.rs"]
        mod usage;
        mod stock {
            use super::sanitize::sanitize_provider_text;
            use super::stream::AnthropicStreamState;
            use serde_json::{Value,json};
            use crate::model_standard::{ContentPart,ModelStreamEvent};
            include!(concat!(env!("PROBE_WORK"), "/stock_dsml.rs"));
        }
        mod fixture {
            include!(concat!(env!("PROBE_WORK"), "/display_probe.rs"));
        }
    }
}
