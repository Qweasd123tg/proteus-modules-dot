use proteus_contracts::app_protocol::StdioOutput;
use serde_json::{Value, json};
use std::io::{self, Read};

fn main() {
    let mut wire = String::new();
    io::stdin().read_to_string(&mut wire).unwrap();
    if std::env::args().nth(1).as_deref() == Some("--legacy") {
        let error = serde_json::from_str::<StdioOutput>(&wire).unwrap_err();
        assert!(error.to_string().starts_with("missing field `type`"));
        println!("legacy fixture reply is not a Rust response");
        return;
    }
    let frames: Vec<StdioOutput> = serde_json::from_str(&wire).unwrap();
    assert_eq!(frames.len(), 7);
    let ids = ["stdio-first", "http-repeat", "http-read", "stdio-read"];
    let mut accepted: Option<Value> = None;
    for (n, frame) in frames.into_iter().enumerate() {
        let StdioOutput::Response {
            id,
            ok,
            output,
            error,
        } = frame
        else {
            panic!("unexpected event");
        };
        if n < 4 {
            assert!(ok);
            assert_eq!(id.as_deref(), Some(ids[n]));
            assert!(error.is_none());
            let result = output.unwrap();
            let execution_id = result["execution_id"].as_str().unwrap();
            assert_ne!(execution_id, ids[n]);
            assert_eq!(
                result["aggregate"],
                json!({"count":2,"sum":8,"min":3,"max":5})
            );
            if let Some(prior) = accepted.as_ref() {
                assert_eq!(prior, &result);
            } else {
                accepted = Some(result);
            }
        } else {
            assert!(!ok);
            assert!(output.is_none());
            let (want_id, want_error) = if n == 4 {
                (Some("http-declined"), "denied")
            } else {
                (None, "invalid")
            };
            assert_eq!(id.as_deref(), want_id);
            assert_eq!(error.as_deref(), Some(want_error));
        }
    }
    println!("7 actual Rust DTO decodes");
}
