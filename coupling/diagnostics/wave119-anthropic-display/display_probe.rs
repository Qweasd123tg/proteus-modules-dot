use super::response::from_anthropic_response;
use super::sanitize::{sanitize_owned_provider_text, sanitize_provider_text};
use super::stream::AnthropicStreamState;
use crate::{ACTIVE, BYTES, CALLS, LIVE, PEAK, Relaxed};
use serde_json::{Value, json};
use std::{hint::black_box, io::Write};

const OPEN: &str = "<｜｜DSML｜｜tool_calls>";
const CLOSE: &str = "</｜｜DSML｜｜tool_calls>";
const TAG: &str = "<｜｜DSML｜｜sample>";
const TAG_CLOSE: &str = "</｜｜DSML｜｜sample>";

fn normalize(mut value: Value) -> Value {
    match &mut value {
        Value::Object(map) => {
            if map.contains_key("part_id") {
                map.insert("part_id".to_owned(), json!("generated-part"));
            }
            if map.contains_key("role") && map.contains_key("parts") {
                map.insert("id".to_owned(), json!("generated-message"));
            }
            if map.contains_key("message_id") {
                map.insert("message_id".to_owned(), json!("generated-message"));
            }
            for (_, child) in map {
                *child = normalize(child.take());
            }
        }
        Value::Array(items) => {
            for child in items {
                *child = normalize(child.take());
            }
        }
        _ => {}
    };
    value
}

#[test]
fn borrowed_owned_and_response_bytes() {
    let mut capture = std::fs::File::create(std::env::var_os("DISPLAY_WIRE").unwrap()).unwrap();
    let fragments = [
        "",
        "　 ",
        "\t",
        " visible 🦀 ",
        "｜｜DSML｜｜",
        "<",
        ">",
        OPEN,
        CLOSE,
        TAG,
        TAG_CLOSE,
        "<｜｜DSML｜｜sample",
        "</｜｜DSML｜｜",
        "\n\r\u{2003}",
        "sample note",
        "\0",
        "tail",
    ];
    let mut checked = 0;
    let mut save = |record: Value| {
        serde_json::to_writer(&mut capture, &record).unwrap();
        capture.write_all(b"\n").unwrap();
    };
    for a in fragments {
        for b in fragments {
            for c in fragments {
                let input = [a, b, c].concat();
                let borrowed = sanitize_provider_text(&input);
                let mut buf = String::with_capacity(input.len() + 45);
                buf.push_str(&input);
                let owned = sanitize_owned_provider_text(buf);
                assert_eq!(borrowed, owned);
                assert_eq!(borrowed.len(), borrowed.capacity());
                assert_eq!(owned.len(), owned.capacity());
                let response = from_anthropic_response(json!({
                    "content": [{"type":"text","text":input}],
                    "stop_reason":"end_turn",
                    "usage":{"input_tokens":4,"output_tokens":8},
                }))
                .unwrap();
                save(json!([
                    borrowed,
                    owned,
                    normalize(serde_json::to_value(response).unwrap())
                ]));
                checked += 1;
            }
        }
    }
    for input in [
        format!(" a{OPEN}sample{CLOSE}b "),
        format!("　{TAG}🦀{TAG_CLOSE}\r\n"),
        format!(" a<{OPEN}sample{CLOSE}｜｜DSML｜｜sample>b "),
        format!("a {OPEN}sample"),
        "before ｜｜DSML｜｜ literal and after".to_owned(),
    ] {
        for split in input.char_indices().map(|(i, _)| i).chain([input.len()]) {
            let mut state = AnthropicStreamState::default();
            let trace = [
                (
                    "content_block_start",
                    json!({"index":0,"content_block":{"type":"text","text":""}}),
                ),
                (
                    "content_block_delta",
                    json!({"index":0,"delta":{"type":"text_delta","text":&input[..split]}}),
                ),
                (
                    "content_block_delta",
                    json!({"index":0,"delta":{"type":"text_delta","text":&input[split..]}}),
                ),
                ("content_block_stop", json!({"index":0})),
                ("message_delta", json!({"delta":{"stop_reason":"end_turn"}})),
                ("message_stop", json!({})),
            ];
            let events = trace
                .into_iter()
                .flat_map(|(kind, data)| state.translate(kind, &data.to_string()))
                .collect::<Vec<_>>();
            save(normalize(serde_json::to_value(events).unwrap()));
            checked += 1;
        }
    }
    println!("exact nonstream/owned/stream projection fixtures={checked}");
}

fn usage(name: &str, input: String, owned: bool) {
    let baseline = LIVE.load(Relaxed);
    PEAK.store(baseline, Relaxed);
    BYTES.store(0, Relaxed);
    CALLS.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let display = black_box(if owned {
        sanitize_owned_provider_text(black_box(input))
    } else {
        sanitize_provider_text(black_box(&input))
    });
    ACTIVE.store(false, Relaxed);
    println!(
        "{name} owned_input={owned}: output={} capacity={} calls={} requests={} peak_extra={}",
        display.len(),
        display.capacity(),
        CALLS.load(Relaxed),
        BYTES.load(Relaxed),
        PEAK.load(Relaxed) - baseline
    );
}
#[test]
fn allocation_examples() {
    let text = "abc 🦀\n".repeat(131072);
    for (label, input) in [
        ("plain", text.trim_end().to_owned()),
        ("literal", format!(" ｜｜DSML｜｜ {text} ")),
        ("block", format!(" {text}{OPEN}sample note{CLOSE} after ")),
        ("loose", format!(" {TAG}{text}{TAG_CLOSE} after ")),
        (
            "mixed",
            format!(" {text}{OPEN}sample note{CLOSE}{TAG}after{TAG_CLOSE} "),
        ),
    ] {
        usage(label, input.clone(), false);
        usage(label, input, true);
    }
}
