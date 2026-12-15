#[path = "crates/proteus-contracts/src/test_alloc.rs"]
mod test_alloc;
use proteus_content_types::{ToolContent as C, ToolResult};
use serde_json::{Value, json};
use std::hint::black_box;
use std::time::Instant;

fn measures(name: &str, result: ToolResult, timing: bool) {
    let (rendered, request) = test_alloc::measure(|| black_box(&result).text_or_status());
    let mut expected = Vec::new();
    result.write_text_or_status(&mut expected).unwrap();
    assert_eq!(rendered.as_bytes(), expected);
    assert_eq!(rendered.len(), rendered.capacity());
    let n = (3_000_000 / (1 + rendered.len())).clamp(10, 50_000);
    let start = Instant::now();
    if timing {
        for _ in 0..n {
            black_box(black_box(&result).text_or_status());
        }
    }
    let period = if timing {
        start.elapsed().as_nanos() / n as u128
    } else {
        0
    };
    println!(
        "{name}\t{}\t{}\t{}\t{period}",
        rendered.len(),
        request.calls,
        request.bytes
    );
}
fn main() {
    let timing = std::env::args().nth(1).is_some();
    let base = || ToolResult::ok("k".into(), "");
    measures("empty", base(), timing);
    measures(
        "plain",
        ToolResult::ok("k".into(), "é".repeat(32768)),
        timing,
    );
    for (key, n, create) in [
        (
            "text",
            4096,
            C::Text {
                text: "abc界🙂".into(),
            },
        ),
        (
            "unicode",
            2,
            C::Text {
                text: "界🦀".repeat(12000),
            },
        ),
        (
            "object",
            4096,
            C::Json {
                value: json!({"text":"a\n🦀","n":10,"arr":[null,123,"α"], "a": true}),
            },
        ),
        ("num", 4096, C::Json { value: json!(55) }),
        (
            "jsonstring",
            4096,
            C::Json {
                value: Value::String("b".repeat(140)),
            },
        ),
        (
            "media",
            4096,
            C::Binary {
                mime_type: "application/octet-stream".into(),
                data: "unused".into(),
            },
        ),
        (
            "bigobj",
            2,
            C::Json {
                value: json!({"s":"Ω".repeat(120000)}),
            },
        ),
    ] {
        for m in [1, 2, 3, 64, 512, 4096].into_iter().filter(|v| *v <= n) {
            let id = format!("{key}.{m}");
            measures(&id, base().with_content(vec![create.clone(); m]), timing);
        }
    }
    for size in [64, 65536, 262144] {
        let text = C::Text {
            text: "x".repeat(size),
        };
        let obj = C::Json {
            value: json!({"ok":true}),
        };
        for (key, items) in [
            ("objtext", vec![obj.clone(), text.clone()]),
            ("textobj", vec![text.clone(), obj.clone()]),
            (
                "mixed",
                vec![text.clone(), obj.clone(), text.clone(), obj.clone()],
            ),
        ] {
            measures(&format!("{key}.{size}"), base().with_content(items), timing);
        }
    }
}
