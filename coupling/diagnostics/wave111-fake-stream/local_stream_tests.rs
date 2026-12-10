use super::*;
use crate::domain::ToolResult;
use futures_util::StreamExt;
use serde_json::Value;

fn request(content: &str, shape: usize) -> CanonicalModelRequest {
    let mut history = vec![];
    if shape == 1 {
        history.push(CanonicalMessage::new(
            MessageRole::Tool,
            vec![ContentPart::ToolResult {
                result: ToolResult::ok("fixture".into(), content),
            }],
        ));
    } else {
        history.push(CanonicalMessage::text(MessageRole::User, content));
    }
    CanonicalModelRequest::new(ModelRef::new("fake", "fixture"), history)
}

fn bytes(events: Vec<ModelStreamEvent>, stream: bool) -> Value {
    let Some(ModelStreamEvent::Response { response }) = events.last() else {
        panic!("missing terminal")
    };
    assert_eq!(response.messages.len(), 1);
    let message = &response.messages[0];
    let mut actual = vec![];
    for event in &events[..events.len() - 1] {
        let ModelStreamEvent::TextDelta {
            message_id,
            phase,
            text,
        } = event
        else {
            panic!("unexpected delta")
        };
        assert_eq!((*message_id, *phase), (message.id, message.phase));
        actual.push(text.as_str());
    }
    let display = message.display_text();
    if stream {
        assert_eq!(
            actual,
            display
                .split_inclusive(char::is_whitespace)
                .collect::<Vec<_>>()
        );
    } else {
        assert!(actual.is_empty());
    }
    let mut data = serde_json::to_value(events).unwrap();
    for event in data.as_array_mut().unwrap() {
        if let Some(delta) = event.get_mut("TextDelta") {
            delta["message_id"] = Value::Null;
        }
        if let Some(completed) = event.get_mut("Response") {
            for msg in completed["response"]["messages"].as_array_mut().unwrap() {
                msg["id"] = Value::Null;
                for part in msg["parts"].as_array_mut().unwrap() {
                    part["part_id"] = Value::Null;
                }
            }
        }
    }
    data
}
#[tokio::test]
async fn exact_local_delta_wire_and_retained_memory() {
    let mut results = vec![];
    for content in [
        "",
        "α",
        "\t α\u{2003}\n🦀 \r\n  ",
        "a  b",
        "\0 hello \u{2028} world\t",
    ] {
        for shape in [0, 1] {
            for mode in [None, Some(None), Some(Some(1))] {
                for requested in [false, true] {
                    let client = mode
                        .map(FakeModelClient::with_streaming)
                        .unwrap_or_default();
                    let mut stream = client
                        .stream_with_mode(request(content, shape), requested)
                        .unwrap();
                    let mut events = vec![];
                    while let Some(result) = stream.next().await {
                        events.push(result.unwrap());
                    }
                    results.push(bytes(events, requested && mode.is_some()));
                }
            }
        }
    }
    println!("{} stream-mode/data fixtures", results.len());
    std::fs::write(
        std::env::var_os("PROTEUS_PROBE_WIRE").unwrap(),
        serde_json::to_vec(&results).unwrap(),
    )
    .unwrap();

    let payload = "sample alpha ".repeat(32 * 1024);
    let req = request(&payload, 0);
    let client = FakeModelClient::with_streaming(None);
    let _ = client
        .stream_with_mode(request("warm", 0), true)
        .unwrap()
        .next()
        .await
        .unwrap();
    crate::LIVE.store(0, crate::Relaxed);
    crate::PEAK.store(0, crate::Relaxed);
    crate::ACTIVE.store(true, crate::Relaxed);
    let mut stream = std::hint::black_box(client.stream_with_mode(req.clone(), true)).unwrap();
    let idle = crate::LIVE.load(crate::Relaxed);
    let construction = crate::PEAK.load(crate::Relaxed);
    let first = stream.next().await.unwrap().unwrap();
    assert!(matches!(&first,ModelStreamEvent::TextDelta{text,..} if text=="Fake "));
    let first_peak = crate::PEAK.load(crate::Relaxed);
    drop(first);
    drop(stream);
    crate::ACTIVE.store(false, crate::Relaxed);
    assert_eq!(crate::LIVE.load(crate::Relaxed), 0);
    println!(
        "{} source bytes: allocated live before first poll {idle}, construction peak {construction}, through first delta peak {first_peak}",
        payload.len()
    );
}
