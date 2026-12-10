mod errors;
mod response;
mod sanitize;
mod usage;
include!("discriminator.rs");
include!("decode_body.rs");
use crate::model_standard::ModelFailure;
use response::from_anthropic_response;
use serde_json::{Value, json};

fn result(record: anyhow::Result<crate::model_standard::CanonicalModelResponse>) -> Value {
    match record {
        Ok(response) => {
            let mut serial = serde_json::to_value(response).unwrap();
            for m in serial["messages"].as_array_mut().unwrap() {
                assert!(m["id"].is_string());
                m["id"] = Value::Null;
                for part in m["parts"].as_array_mut().unwrap() {
                    assert!(part["part_id"].is_string());
                    part["part_id"] = Value::Null;
                }
            }
            json!({"response":serial})
        }
        Err(e) => json!({"display":e.to_string(),"failure":ModelFailure::from_error(&e)}),
    }
}
pub(crate) fn run() {
    let mut outcomes = Vec::new();
    for status in [200, 201, 204, 302, 400, 429, 529, 598] {
        let st = reqwest::StatusCode::from_u16(status).unwrap();
        for stop in [
            None,
            Some("end_turn"),
            Some("max_tokens"),
            Some("tool_use"),
            Some("model_context_window_exceeded"),
            Some("unknown"),
        ] {
            for content in [
                json!([]),
                json!([{"type":"text","text":" \u{2003}\u{3000}Привет  \n\t"}]),
                json!([{"type":"thinking","thinking":" raw reasoning ","signature":"sig"},{"type":"redacted_thinking","data":"opaque","extra":42},{"type":"tool_use","name":"no_execution","id":"call","input":{"x":1}},{"type":"text","text":"\0 alert "}]),
                json!([{"type":"redacted_thinking","data":0}]),
                json!([{"type":"tool_use","input":{}}]),
                json!({}),
            ] {
                let wire=json!({"content":content,"usage":{"input_tokens":17,"output_tokens":3,"cache_creation_input_tokens":5},"stop_reason":stop,"extra":{"keep":"unchanged"}}).to_string();
                outcomes.push(result(decode_body(st, wire)));
            }
        }
        for raw in [
            "not JSON",
            "null",
            r#"{"error":{"type":"invalid_request_error","message":"prompt is too long: fixture"}}"#,
            r#"{"error":{"type":"overloaded_error","message":"fixture"}}"#,
            r#"{"error":"fixed upstream error","content":[{"type":"redacted_thinking","data":0}],"stop_reason":"model_context_window_exceeded"}"#,
        ] {
            outcomes.push(result(decode_body(st, raw.into())));
        }
    }
    std::fs::write(
        std::env::args().nth(1).unwrap(),
        serde_json::to_vec(&outcomes).unwrap(),
    )
    .unwrap();
    println!("{} status/body fixtures", outcomes.len());
    let source = "a".repeat(1_048_576);
    let wire =
        json!({"content":[{"type":"text","text":source}],"stop_reason":"end_turn"}).to_string();
    let st = reqwest::StatusCode::OK;
    let _ = decode_body(st, wire.clone()).unwrap();
    crate::LIVE.store(0, crate::Relaxed);
    crate::PEAK.store(0, crate::Relaxed);
    crate::ACTIVE.store(true, crate::Relaxed);
    let terminal = std::hint::black_box(decode_body(st, wire.clone())).unwrap();
    crate::ACTIVE.store(false, crate::Relaxed);
    assert_eq!(terminal.messages[0].display_text(), source);
    assert_eq!(terminal.provider_metadata["content"][0]["text"], source);
    assert!(crate::LIVE.load(crate::Relaxed) > 2_097_152);
    println!(
        "1-MiB fixture peak-live requested bytes: {}",
        crate::PEAK.load(crate::Relaxed)
    );
}
