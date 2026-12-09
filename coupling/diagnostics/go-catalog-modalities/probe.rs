#[allow(dead_code)]
mod a {
    include!("baseline.rs");
}
#[allow(dead_code)]
mod b {
    include!("work/model/model-pack/src/adapters/openai/go/catalog.rs");
}
use serde_json::{Value, json};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
    time::Instant,
};

struct Meter;
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(l.size(), Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(l.size(), Relaxed);
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(n, Relaxed);
        unsafe { System.realloc(p, l, n) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
}
#[global_allocator]
static METER: Meter = Meter;
const SEED: &[u8] = include_bytes!("seed.json");

macro_rules! project {
    ($module:ident,$bytes:expr) => {{
        $module::Models::parse_with_catalog($bytes)
            .map(|(models, catalog)| {
                let properties: Vec<_> = catalog
                    .models
                    .iter()
                    .map(|row| {
                        let x = models.get(&row.id).unwrap();
                        json!([x.descriptor(), x.sampling()])
                    })
                    .collect();
                json!([catalog, properties])
            })
            .map_err(|e| e.chain().map(ToString::to_string).collect::<Vec<_>>())
    }};
}
fn compare(bytes: &[u8]) {
    assert_eq!(
        project!(a, bytes),
        project!(b, bytes),
        "{}",
        String::from_utf8_lossy(bytes)
    );
}

#[test]
fn output_and_exact_error_chain_match() {
    compare(SEED);
    println!(
        "stock seed {} rows",
        project!(b, SEED).unwrap()[0]["models"]
            .as_array()
            .unwrap()
            .len()
    );
    let inputs: [Value; 15] = [
        json!([]),
        json!(["image"]),
        json!(["image/"]),
        json!(["images", "Image", "audio/image", "ภาพ"]),
        json!(null),
        json!(false),
        json!("image"),
        json!({}),
        json!(["image", null]),
        json!(["image", 42]),
        json!(["image", false]),
        json!(["image", {}]),
        json!(["image", ["image"]]),
        json!([42, "image"]),
        json!(["", "🌍"]),
    ];
    let mut count = 1;
    for kind in ["chat", "embedding", "audio"] {
        for input in &inputs {
            for first in [true, false] {
                let fixture = json!({"id":"tested","name":"  tested  ","type":kind,"modalities":{"input":input},
                    "capabilities":{"tools":{"supported":true},"reasoning":{"supported":true,"effort":["low","high"]},"temperature":true},
                    "limit":{"input":32,"context":48,"output":20}});
                let spare = json!({"id":"other","type":"chat","status":"deprecated"});
                let data = if first {
                    vec![fixture, spare]
                } else {
                    vec![spare, fixture]
                };
                compare(json!({"data":data}).to_string().as_bytes());
                count += 1;
            }
        }
    }
    for input in [
        br#"{"data":[{"id":"escaped","type":"chat","modalities":{"input":["text","\u0069mage\u002fpng"]}}]}"#.as_slice(),
        br#"{"data":[{"id":"escaped","type":"chat","modalities":{"input":["\uD800"]}}]}"#,
        br#"{"data":[{"id":"cut","type":"chat","modalities":{"input":["image","#,
        br#"{"data":[{"id":"empty","type":"chat","modalities":{}},{"id":"absent","type":"chat"}]}"#,
        br#"{"data":[{"id":"dup","type":"chat","modalities":{"input":["image"],"input":[]}}]}"#,
        br#"{"data":[{"id":"invalid","type":"chat","modalities":{"input":["image",0]}},{"id":"invalid","type":"chat"}]}"#,
        br#"{"data":[{"id":"","type":"chat","modalities":{"input":[]}}]}"#,
        br#"{"data":[{"id":"not-a-chat","type":"embedding","modalities":{"input":["image"]}}]}"#,
    ] {compare(input);count+=1;}
    for len in 0..32 {
        for i in 0..=len {
            let mut input = vec![json!("text"); len + 1];
            input[i] = json!("image/png");
            let row = json!({"id":"x","type":"chat","modalities":{"input":input}});
            compare(json!({"data":[row]}).to_string().as_bytes());
            count += 1;
            input[len] = json!(42);
            let row = json!({"id":"x","type":"chat","modalities":{"input":input}});
            compare(json!({"data":[row]}).to_string().as_bytes());
            count += 1;
        }
    }
    println!("{count} whole-catalog comparisons, including exact errors");
}

macro_rules! parse_fixture {
    ($name:ident,$m:ident) => {
        fn $name(raw: &[u8]) -> usize {
            let (models, catalog) = $m::Models::parse_with_catalog(raw).unwrap();
            let row = &catalog.models[0];
            black_box(
                models
                    .get(&row.id)
                    .unwrap()
                    .descriptor()
                    .supports_image_input,
            );
            catalog.models.len()
        }
    };
}
parse_fixture!(parse_a, a);
parse_fixture!(parse_b, b);

fn measure(f: fn(&[u8]) -> usize, raw: &[u8], n: usize) -> (usize, usize, u128) {
    let calls = CALLS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let st = Instant::now();
    for _ in 0..n {
        black_box(f(black_box(raw)));
    }
    let us = st.elapsed().as_micros();
    (CALLS.load(Relaxed) - calls, BYTES.load(Relaxed) - bytes, us)
}
fn bench(name: &str, raw: &[u8], n: usize) {
    let a = measure(parse_a, raw, 1);
    let b = measure(parse_b, raw, 1);
    assert!(b.0 < a.0);
    assert!(b.1 < a.1);
    println!(
        "{name}: A {} requests for {} bytes, B {} requests for {} bytes per parse",
        a.0, a.1, b.0, b.1
    );
    let (mut prev, mut next) = (vec![], vec![]);
    for i in 0..7 {
        if i % 2 == 0 {
            prev.push(measure(parse_a, raw, n).2);
            next.push(measure(parse_b, raw, n).2);
        } else {
            next.push(measure(parse_b, raw, n).2);
            prev.push(measure(parse_a, raw, n).2);
        }
    }
    println!("{name} ({n} parses/series), microsec A={prev:?} B={next:?}");
    prev.sort();
    next.sort();
    println!("{name} median microseconds: {} -> {}", prev[3], next[3]);
}
#[test]
fn allocation_witness() {
    bench("stock", SEED, 200);
    let raw = json!({"data":(0..1000).map(|i|json!({
        "id":format!("model-{i}"), "type":"chat", "modalities":{"input":["text","image/jpeg","image/png","image/webp","image/gif"]}
    })).collect::<Vec<_>>()}).to_string();
    compare(raw.as_bytes());
    bench("synthetic 1000 rows", raw.as_bytes(), 15);
}
