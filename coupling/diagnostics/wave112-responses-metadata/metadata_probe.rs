use crate::domain::ModelRef;
use crate::model_standard::{CanonicalMessage, CanonicalModelRequest, MessageRole};
use serde_json::{Value, json};
use std::collections::BTreeMap;

fn encode(
    configured: Value,
    overrides: BTreeMap<String, String>,
) -> (anyhow::Result<Value>, Option<(usize, usize)>) {
    let profile = match model_profile::OpenAiModelProfile::from_provider_config(&configured) {
        Ok(v) => v,
        Err(e) => return (Err(e), None),
    };
    let request = CanonicalModelRequest::new(
        ModelRef::new("fixture", "fixture"),
        vec![CanonicalMessage::text(MessageRole::User, " α 🦀")],
    )
    .with_client_metadata(overrides);
    let cache = OpenAiPromptCacheConfig::default();
    let (out, calls, bytes) =
        crate::measured(|| request::to_openai_request_with_cache(&request, &cache, &profile));
    (out, Some((calls, bytes)))
}
pub(crate) fn run() {
    let mut results = vec![];
    let items = [
        ("", ""),
        ("a\u{2003}", "unicode"),
        ("Z", "zero\0\t"),
        ("🍎", "very \r\n normal"),
        ("before", ""),
        ("zz", "last"),
        ("same", "this overlaps"),
    ];
    for keys in 0..(1 << items.len()) {
        let key_values: Vec<_> = items
            .iter()
            .enumerate()
            .filter(|(i, _)| keys & (1 << i) != 0)
            .map(|(_, v)| *v)
            .collect();
        for qualifier in [0, 1, 2, 3, 4] {
            let configured = json!({"client_metadata":key_values.iter().rev().map(|(k,v)|((*k).to_owned(),(*v).to_owned())).collect::<BTreeMap<_,_>>()});
            let overrides = items
                .iter()
                .skip(qualifier)
                .step_by(2)
                .map(|(k, v)| ((*k).to_owned(), format!("overrides:{v}")))
                .collect::<BTreeMap<_, _>>();
            results.push(json!({"body":encode(configured,overrides).0.unwrap()}));
        }
    }
    for invalid in [
        Value::Null,
        json!("text"),
        json!({"key":false}),
        json!({"invalid":[]}),
    ] {
        results.push(json!({"error":encode(json!({"client_metadata":invalid}),BTreeMap::new()).0.unwrap_err().to_string()}));
    }
    for mode in ["absent", "profile only", "request only"] {
        let config = if mode == "profile only" {
            json!({"client_metadata":{"a":"","z":"last"}})
        } else {
            json!({})
        };
        let overrides = if mode == "request only" {
            BTreeMap::from([("a".into(), "".into()), ("z".into(), "last".into())])
        } else {
            BTreeMap::new()
        };
        let body = encode(config, overrides).0.unwrap();
        if mode == "absent" {
            assert!(body.get("client_metadata").is_none());
        } else {
            assert_eq!(body["client_metadata"], json!({"a":"","z":"last"}));
        }
        results.push(json!({"body":body}));
    }
    let out = std::env::args_os().nth(1).unwrap();
    println!("{} exact encoder cases", results.len());
    std::fs::write(out, serde_json::to_vec(&results).unwrap()).unwrap();
    for (len, overlap) in [
        (1, 0),
        (3, 0),
        (3, 2),
        (3, 3),
        (32, 0),
        (32, 16),
        (32, 32),
        (512, 0),
        (512, 256),
        (512, 512),
    ] {
        let configured = (0..len)
            .map(|i| (format!("k{i:04}"), format!("config-{i:04}")))
            .collect::<BTreeMap<_, _>>();
        let overrides = (len - overlap..2 * len - overlap)
            .map(|i| (format!("k{i:04}"), format!("request-{i:04}")))
            .collect::<BTreeMap<_, _>>();
        let (r, stats) = encode(json!({"client_metadata":configured}), overrides);
        assert_eq!(
            r.unwrap()["client_metadata"].as_object().unwrap().len(),
            2 * len - overlap
        );
        println!("per side {len}, overlap {overlap}: {:?}", stats.unwrap());
    }
}
