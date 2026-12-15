#[path = "crates/proteus-contracts/src/test_alloc.rs"]
mod test_alloc;
use proteus_content_types::{ToolContent as C, ToolResult};
use serde_json::json;
fn main() {
    for size in [1, 8, 64, 512, 4096, 131072] {
        let symbol = "λ".repeat(size);
        let variants = [
            C::Text {
                text: symbol.clone(),
            },
            C::Json {
                value: json!({"a":[symbol]}),
            },
            C::Json {
                value: json!(symbol),
            },
            C::Json { value: json!(1) },
            C::Json {
                value: json!({"is":false}),
            },
            C::Binary {
                mime_type: "a/b".into(),
                data: "ignored".into(),
            },
            C::Text { text: "a".into() },
            C::Json {
                value: json!("\n".repeat(size)),
            },
        ];
        for (a, head) in variants.iter().enumerate() {
            for (b, tail) in variants.iter().enumerate() {
                for (c, rest) in variants.iter().enumerate() {
                    for n in [0, 3] {
                        let mut pieces = vec![head.clone(); 3];
                        pieces.push(tail.clone());
                        for _ in 0..n {
                            pieces.push(rest.clone());
                        }
                        if n == 0 && c != 0 {
                            continue;
                        }
                        let r = ToolResult::ok("probe".into(), "").with_content(pieces);
                        let (got, requests) = test_alloc::measure(|| r.text_or_status());
                        let mut stream = vec![];
                        r.write_text_or_status(&mut stream).unwrap();
                        assert_eq!(got.as_bytes(), stream);
                        assert_eq!(got.len(), got.capacity());
                        println!(
                            "{size}/{a}/{b}/{c}/{n}\t{}\t{}\t{}",
                            got.len(),
                            requests.calls,
                            requests.bytes
                        );
                    }
                }
            }
        }
    }
}
