#![allow(dead_code)]
use proteus_contracts::{domain, model_standard};
mod adapters {
    include!("counter.rs");
    #[path = "."]
    mod anth {
        include!("model/model-pack/src/adapters/anthropic/discriminator.rs");
        #[path = "model/model-pack/src/adapters/anthropic/baseline.rs"]
        mod baseline;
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

        use crate::model_standard::{ContentPart, FinishReason, ModelStreamEvent};
        use serde_json::{Value, json};

        fn trace(
            status: u16,
            stop: Option<&str>,
            args: Option<&str>,
            text_blocks: usize,
            mut feed: impl FnMut(&str, &str) -> Vec<ModelStreamEvent>,
        ) -> Vec<ModelStreamEvent> {
            let mut events = Vec::new();
            let mut send = |kind: &str, data: Value| {
                events.extend(feed(kind, &data.to_string()));
            };
            send(
                "message_start",
                json!({"message":{"usage":{"input_tokens":37,"output_tokens":1,"cache_read_input_tokens":10}}}),
            );
            send(
                "content_block_start",
                json!({"index":0,"content_block":{"type":"thinking","thinking":"note","signature":"sig"}}),
            );
            for i in 1..=text_blocks {
                send(
                    "content_block_start",
                    json!({"index":i,"content_block":{"type":"text","text":format!("row {i} あ")}}),
                );
                send("content_block_stop", json!({"index":i}));
            }
            let opaque_i = text_blocks + 1;
            send(
                "content_block_start",
                json!({"index":opaque_i,"content_block":{"type":"redacted_thinking","data":"fixture","untouched":{"parts":["α",1]}}}),
            );
            if let Some(args) = args {
                let tool_i = opaque_i + 1;
                send(
                    "content_block_start",
                    json!({"index":tool_i,"content_block":{"type":"tool_use","id":"fixture","name":"no_execution","input":{"default":true}}}),
                );
                send(
                    "content_block_delta",
                    json!({"index":tool_i,"delta":{"type":"input_json_delta","partial_json":args}}),
                );
            }
            send(
                "message_delta",
                json!({"delta":{"stop_reason":stop},"usage":{"output_tokens":8}}),
            );
            send("message_stop", json!({}));
            let last = events.last().expect("one or more events");
            match last {
                ModelStreamEvent::Response { response } => {
                    let parts = &response.messages[0].parts;
                    assert_eq!(
                        parts
                            .iter()
                            .filter(|part| matches!(part.payload, ContentPart::Text { .. }))
                            .count(),
                        text_blocks
                    );
                    assert_eq!(
                        parts
                            .iter()
                            .filter(|part| matches!(part.payload, ContentPart::Opaque { .. }))
                            .count(),
                        1
                    );
                    assert_eq!(
                        parts
                            .iter()
                            .filter(|part| matches!(part.payload, ContentPart::Reasoning { .. }))
                            .count(),
                        1
                    );
                    let calls = usize::from(stop == Some("tool_use") && args.is_some());
                    assert_eq!(response.tool_calls.len(), calls);
                    assert_eq!(
                        parts
                            .iter()
                            .filter(|part| matches!(part.payload, ContentPart::ToolCall { .. }))
                            .count(),
                        calls
                    );
                    assert_eq!(
                        response.finish_reason,
                        match stop {
                            Some("end_turn" | "stop_sequence") => FinishReason::Stop,
                            Some("max_tokens" | "model_context_window_exceeded") =>
                                FinishReason::Length,
                            Some("tool_use") if calls != 0 => FinishReason::ToolCalls,
                            _ => FinishReason::Unknown,
                        }
                    );
                }
                ModelStreamEvent::Error { .. } => {
                    assert!(
                        (status == 200 && stop == Some("model_context_window_exceeded"))
                            || (stop == Some("tool_use") && args == Some("{"))
                    );
                }
                other => panic!("unexpected terminal: {other:?}"),
            }
            events
        }

        fn stable_wire(events: Vec<ModelStreamEvent>) -> Vec<u8> {
            let id = events.iter().find_map(|event| match event {
                ModelStreamEvent::TextDelta { message_id, .. } => Some(*message_id),
                ModelStreamEvent::Response { response } => Some(response.messages[0].id),
                _ => None,
            });
            let mut value = serde_json::to_value(&events).unwrap();
            // Each state generates fresh IDs. Check that all observed rows and
            // events used the same ID before replacing it in the oracle.
            if let Some(id) = id {
                let serialized = serde_json::to_value(id).unwrap();
                for event in value.as_array_mut().unwrap() {
                    for (kind, object) in event.as_object_mut().unwrap() {
                        match kind.as_str() {
                            "TextDelta" => {
                                assert_eq!(object["message_id"], serialized);
                                object["message_id"] = Value::Null;
                            }
                            "Response" => {
                                assert_eq!(object["response"]["messages"][0]["id"], serialized);
                                object["response"]["messages"][0]["id"] = Value::Null;
                                let mut seen = std::collections::HashSet::new();
                                for part in object["response"]["messages"][0]["parts"]
                                    .as_array_mut()
                                    .unwrap()
                                {
                                    let id = part["part_id"].as_str().expect("generated part ID");
                                    assert!(!id.is_empty() && seen.insert(id.to_owned()));
                                    part["part_id"] = Value::Null;
                                }
                            }
                            _ => (),
                        }
                    }
                }
            }
            serde_json::to_vec(&value).unwrap()
        }

        #[test]
        fn terminal_projection_keeps_success_failure_and_usage_packet_bytes() {
            let mut count = 0;
            for raw_status in [200, 201, 204] {
                let status = reqwest::StatusCode::from_u16(raw_status).unwrap();
                for stop in [
                    None,
                    Some("end_turn"),
                    Some("stop_sequence"),
                    Some("tool_use"),
                    Some("max_tokens"),
                    Some("model_context_window_exceeded"),
                    Some("future"),
                ] {
                    for args in [None, Some(""), Some("{"), Some(r#"{"answer":"42"}"#)] {
                        for text_blocks in [0, 1, 8, 512] {
                            let mut before = baseline::AnthropicStreamState::new(status);
                            let mut after = stream::AnthropicStreamState::new(status);
                            assert_eq!(
                                stable_wire(trace(raw_status, stop, args, text_blocks, |e, d| {
                                    before.translate(e, d)
                                })),
                                stable_wire(trace(raw_status, stop, args, text_blocks, |e, d| {
                                    after.translate(e, d)
                                })),
                            );
                            count += 1;
                        }
                    }
                }
            }
            println!(
                "{count} terminal trace A/B cases; identical serialized events/errors after normalizing per-run message/part IDs."
            );
        }
    }
}
