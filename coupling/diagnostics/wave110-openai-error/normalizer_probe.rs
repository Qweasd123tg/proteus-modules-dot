#[cfg(not(lazy_wire))]
include!("old_body.rs");

fn fixture_http(status: reqwest::StatusCode, input: Vec<u8>) -> ModelFailure {
    #[cfg(not(lazy_wire))]
    {
        fixture_http_projection(status, input)
    }
    #[cfg(lazy_wire)]
    {
        failure_from_http_error_body(status, &input)
    }
}

#[test]
fn body_and_event_normalization_preserves_diagnostics_and_scratch() {
    use reqwest::StatusCode;
    use serde_json::json;
    let mut results = Vec::new();
    let shapes = [
        json!({}),
        json!({"error":null}),
        json!({"error":"generic"}),
        json!({"error":{"message":null,"code":"ordinary"}}),
        json!({"error":{"message":6,"code":"ordinary"}}),
        json!({"error":{"message":"","code":"ordinary"}}),
        json!({"error":{"message":" \0notice 🧪\u{2003} \r\n","code":"ordinary"}}),
        json!({"error":{"message":"cost","code":"context_length_exceeded"}}),
        json!({"error":{"message":false,"code":"context_length_exceeded"}}),
        json!({"error":{"message":"too short","code":"context_length_exceeded_extra"}}),
        json!({"message":"top level \u{2003}", "code":"ordinary"}),
        json!([{"message":"not object","code":"ordinary"}]),
    ];
    for raw in [b"not JSON".as_slice(), b"\xf0\x9f\x92", b" ", b"null", b""] {
        for status in [400, 404, 409, 413, 422, 429, 500, 503] {
            results.push(fixture_http(
                StatusCode::from_u16(status).unwrap(),
                raw.to_vec(),
            ));
        }
    }
    for shape in &shapes {
        let encoded = serde_json::to_vec(&shape).unwrap();
        for status in [400, 404, 409, 413, 422, 429, 500, 503] {
            results.push(fixture_http(
                StatusCode::from_u16(status).unwrap(),
                encoded.clone(),
            ));
        }
        results.push(failure_from_sse_error(
            shape,
            "fixture raw fallback \u{2003}",
        ));
    }
    let out = std::env::var_os("PROTEUS_PROBE_WIRE").unwrap();
    println!("{} exact body/SSE diagnostic fixtures", results.len());
    std::fs::write(out, serde_json::to_vec(&results).unwrap()).unwrap();

    let detail = "x".repeat(15_900);
    for has_message in [true, false] {
        let input = serde_json::to_vec(&json!({
            "error": if has_message {json!({"message":"model notice"})} else {json!({"label":"unknown"})},
            "extra":detail
        })).unwrap();
        assert!(input.len() < MAX_ERROR_BODY_BYTES);
        let (failure, calls, bytes) =
            crate::measured(move || fixture_http(StatusCode::BAD_REQUEST, input));
        if has_message {
            assert_eq!(failure.message, "model notice")
        } else {
            assert!(failure.message.starts_with("OpenAI API error 400"));
            assert!(failure.message.contains(&detail));
        }
        println!(
            "15.9 kB body detail, parsed message {has_message}: calls {calls}, requested bytes {bytes}"
        );
    }
}
