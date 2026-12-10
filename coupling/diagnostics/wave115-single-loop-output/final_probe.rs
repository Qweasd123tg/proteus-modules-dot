use super::*;
use crate::alloc_probe::{ACTIVE, BYTES, CALLS, LIVE, PEAK};
use proteus_contracts::contracts::{WorkflowCheckpointAck, WorkflowHistoryUpdate};
use std::sync::atomic::Ordering::Relaxed;

fn body(text: &str, attachment: &str) -> CanonicalMessage {
    CanonicalMessage::new(
        MessageRole::Assistant,
        vec![
            ContentPart::Text { text: text.into() },
            ContentPart::Opaque {
                format: "fixture/metadata".into(),
                data: json!({"aux":attachment}),
            },
        ],
    )
}
fn normalized(mut row: Value) -> Value {
    if let Some(obj) = row.as_object_mut() {
        if obj.contains_key("id") {
            obj["id"] = Value::Null;
        }
        if let Some(parts) = obj.get_mut("parts").and_then(Value::as_array_mut) {
            for part in parts {
                part["part_id"] = Value::Null;
            }
        }
    }
    row
}
#[test]
fn acknowledgement_does_not_supply_provider_text_or_move_checkpoint_error() {
    let mut outputs = vec![];
    for reply in [
        "",
        "  \t ",
        "α🦀\n",
        "<empty model response>",
        " \u{2003} marker \0",
    ] {
        for mode in 0..4 {
            let input = workflow_input("finish from synthetic provider");
            let reply_message = body(reply, "auxiliary");
            let mut rewritten = reply_message.clone();
            rewritten.parts[0].payload = ContentPart::Text {
                text: "settled storage has different text".into(),
            };
            let mut host = FakeHost::with_responses(vec![CanonicalModelResponse::new(
                reply_message,
                vec![],
                FinishReason::Stop,
            )]);
            if mode == 1 || mode == 2 {
                let mut ack = input.history.clone();
                ack.push(rewritten.clone());
                *host.checkpoint_ack.lock().unwrap() = Some(WorkflowCheckpointAck {
                    history: WorkflowHistoryUpdate::new(vec![rewritten]),
                    messages: ack,
                    revision: (mode == 1).then_some(55),
                });
            }
            if mode == 3 {
                host.checkpoint_failure = Some(ProcessModuleError::new("inert checkpoint failed"));
            }
            let result = CodingSingleLoopWorkflow::default().run(input, &mut host);
            let observed = host.checkpoints.lock().unwrap();
            let events = host.events.lock().unwrap();
            assert_eq!(observed.len(), 1);
            outputs.push(match result {
                Ok(output)=>{
                    assert_ne!(mode,3);
                    assert_eq!(output.output.text,if reply.is_empty() {"<empty model response>"} else {reply});
                    let persisted=if mode==1 {"settled storage has different text"} else {reply};
                    assert!(matches!(&output.new_messages[0].parts[0].payload, ContentPart::Text { text } if text == persisted));
                    assert!(matches!(events.last(),Some(Event::TurnFinished{output:done}) if done.text==output.output.text));
                    json!({"text":output.output.text,
                        "persistent":normalized(serde_json::to_value(&output.new_messages[0]).unwrap()),
                        "committed":normalized(serde_json::to_value(&observed[0].history.new_messages[0]).unwrap()),
                        "event_count":events.len()})
                },
                Err(error)=>{
                    assert_eq!(mode,3);
                    assert_eq!(error.message,"inert checkpoint failed");
                    assert!(events.iter().all(|event|!matches!(event,Event::TurnFinished{..})));
                    json!({"error":error.message,"event_count":events.len()})
                }
            });
        }
    }
    std::fs::write(
        std::env::var_os("PROTEUS_PROBE_WIRE").unwrap(),
        serde_json::to_vec(&outputs).unwrap(),
    )
    .unwrap();
    println!("{} exact final/ACK fixture cases", outputs.len());
}
#[test]
fn large_opaque_response_is_not_needed_for_visible_text() {
    let input = workflow_input("summarize fixture");
    let detail = "x".repeat(1_048_576);
    let mut warm = FakeHost::with_responses(vec![CanonicalModelResponse::new(
        body("warm", "scratch"),
        vec![],
        FinishReason::Stop,
    )]);
    let workflow = CodingSingleLoopWorkflow::default();
    let _ = workflow.run(input.clone(), &mut warm).unwrap();
    LIVE.store(0, Relaxed);
    PEAK.store(0, Relaxed);
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let mut host = FakeHost::with_responses(vec![CanonicalModelResponse::new(
        body("result", &detail),
        vec![],
        FinishReason::Stop,
    )]);
    let output = std::hint::black_box(workflow.run(input.clone(), &mut host)).unwrap();
    ACTIVE.store(false, Relaxed);
    assert_eq!(output.output.text, "result");
    assert_eq!(output.new_messages.len(), 1);
    assert!(
        matches!(&output.new_messages[0].parts[1].payload,ContentPart::Opaque{data,..} if data["aux"]==detail)
    );
    println!(
        "1 MiB opaque fixture alloc/realloc {}, requested bytes {}, tracked peak {}",
        CALLS.load(Relaxed),
        BYTES.load(Relaxed),
        PEAK.load(Relaxed)
    );
}
