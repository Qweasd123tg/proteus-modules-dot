use std::time::Duration;

use proteus_extension::{ApiError, Host, Result, Server, Value, json};

fn record(label: &str, result: Result<Value>) {
    let value = match result {
        Ok(value) => json!({"ok": value}),
        Err(error) => json!({
            "status": error.downcast_ref::<ApiError>().map(|e| e.status),
            "message": error.to_string(),
        }),
    };
    println!("{}", json!([label, value]));
}

fn main() {
    let origin = std::env::args().nth(1).expect("loopback scope");
    let mut host = Host::default();
    host.server = Some(Server {
        origin,
        token: "fixture".into(),
    });
    host.session = Some("/active & ж".into());
    let check_session = || Some("/active & ж");
    record(
        "active",
        host.api(
            "/active",
            &[("q", "space + &"), ("repeat", "a"), ("repeat", "b")],
        ),
    );
    record(
        "other",
        host.api_for("/other", &[("q", "é")], Some("/explicit")),
    );
    record("global", host.api_for("/global", &[], None));
    assert_eq!(host.session.as_deref(), check_session());
    record("raw", host.api_text("/raw", &[]).map(Value::String));
    record("raw-empty", host.api_text("/empty", &[]).map(Value::String));
    record("json-empty", host.api("/empty", &[]));
    record("malformed", host.api("/malformed", &[]));
    record(
        "raw-malformed",
        host.api_text("/malformed", &[]).map(Value::String),
    );
    let body = json!({"label":"запись\r\n","parts":[null,42]});
    record("default-post", host.post("/post", body.clone()));
    record(
        "timed-post",
        host.post_with_timeout("/post", body, Duration::from_secs(3)),
    );
    record("denied", host.api("/denied", &[]));
    record(
        "raw-denied",
        host.api_text("/denied", &[]).map(Value::String),
    );
    record("plain-denied", host.api("/plain-denied", &[]));
    record("inspector", host.deferred_commit_inspector("aaaaaaa"));
    let prepared = host.prepare_get("/deferred").unwrap();
    let prepared_denial = host.prepare_get("/denied").unwrap();
    let prepared_bad = host.prepare_get("/malformed").unwrap();
    host.session = Some("/not-the-captured-session".into());
    host.server = None;
    record("offline-raw", host.api_text("/raw", &[]).map(Value::String));
    record("offline-json", host.api("/active", &[]));
    drop(host);
    record("deferred", prepared());
    record("deferred-denied", prepared_denial());
    record("deferred-malformed", prepared_bad());
}
