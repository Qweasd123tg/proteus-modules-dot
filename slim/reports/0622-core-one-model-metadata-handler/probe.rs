include!("model_process.rs");

use proteus_contracts::model_standard::ModelInputEstimateRequest;

async fn read_metadata(
    adapter: Arc<dyn Model>,
    method: &str,
    request: ModelInputEstimateRequest,
) -> anyhow::Result<Value> {
    Ok(match method {
        "catalog" => json!(adapter.catalog().await?),
        "quota" => json!(adapter.quota().await?),
        "estimate_input" => json!(adapter.estimate_input(request).await?),
        _ => unreachable!(),
    })
}

async fn probe_case(method: &'static str, case: &'static str) -> String {
    let cwd = tempfile::tempdir().unwrap();
    let marker = cwd.path().join("marker");
    let pid_marker = cwd.path().join("pid");
    let wire = cwd.path().join("wire");
    let mut setup = settings();
    setup["pid_marker"] = json!(pid_marker);
    setup["probe_marker"] = json!(marker);
    setup["probe_wire"] = json!(wire);
    setup["features"] = json!([
        "model.catalog.v1",
        "model.quota.v1",
        "model.input_estimate.v1"
    ]);
    let mut req = ModelInputEstimateRequest {
        model: ModelRef::new("external", "fixture"),
        parts: CanonicalMessage::new(
            MessageRole::Assistant,
            vec![ContentPart::Opaque {
                format: "arch138/record".into(),
                data: json!({"source":"проверка 🦀"}),
            }],
        )
        .parts,
    };
    req.parts[0].part_id = uuid::Uuid::from_u128(1234);
    if case == "preflight" {
        req.parts.push(req.parts[0].clone());
    }
    setup["expected_estimate_input"] = json!(req);
    let (key, valid, invalid) = match method {
        "catalog" => (
            "catalog",
            json!({"models":[{"id":"a","display_name":"A","description":null,"hidden":false,"reasoning_efforts":["low","high"],"default_reasoning_effort":"high"}]}),
            json!({"models":[{"id":"a","display_name":"A","description":null,"hidden":false,"reasoning_efforts":["low","low"],"default_reasoning_effort":"low"}]}),
        ),
        "quota" => (
            "quota",
            json!({"observed_at":1,"plan":null,"buckets":[],"credits":null}),
            json!({"observed_at":0,"plan":null,"buckets":[],"credits":null}),
        ),
        "estimate_input" => (
            "input_estimate",
            json!({"parts":[{"part_id":req.parts[0].part_id,"tokens":42}]}),
            json!({"parts":[{"part_id":uuid::Uuid::from_u128(1235),"tokens":42}]}),
        ),
        _ => unreachable!(),
    };
    setup[key] = valid.clone();
    match case {
        "unsupported" => {
            setup["features"] = json!([]);
            setup[key] = json!({"unexpected":true});
        }
        "null" => setup[key] = Value::Null,
        "semantic" => setup[key] = invalid,
        "shape" => setup[key] = json!({"unexpected":true}),
        "remote" => {
            setup["metadata_errors"] =
                json!({(method):"UnsupportedFeature: not an admission refusal"})
        }
        "drop" | "timeout" => setup["probe_wait"] = json!(30.0),
        "cap" => setup["probe_wait"] = json!(5.5),
        "ok" | "preflight" => {}
        _ => unreachable!(),
    }
    let mut cfg = config("external", setup);
    let mut component = serde_json::to_value(&cfg.components["independent"]).unwrap();
    component["args"][1] =
        json!(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/arch138.py"));
    if case == "timeout" {
        component["exports"]["model"]["external"]["timeout_ms"] = json!(500);
    }
    cfg.components.insert(
        "independent".into(),
        serde_json::from_value(component).unwrap(),
    );
    let adapter = model(&cfg, cwd.path()).unwrap();
    let output = if case == "drop" {
        let task = tokio::spawn(read_metadata(adapter.clone(), method, req.clone()));
        marker_is(&marker, "started").await;
        task.abort();
        assert!(task.await.unwrap_err().is_cancelled());
        marker_is(&marker, "canceled").await;
        "canceled".to_string()
    } else {
        let out = read_metadata(adapter.clone(), method, req.clone()).await;
        match case {
            "ok" => assert_eq!(out.as_ref().unwrap(), &valid),
            "unsupported" | "null" => assert_eq!(out.as_ref().unwrap(), &Value::Null),
            "semantic" => assert!(
                out.as_ref()
                    .unwrap_err()
                    .to_string()
                    .starts_with("invalid model ")
            ),
            "shape" => assert!(
                out.as_ref()
                    .unwrap_err()
                    .to_string()
                    .contains("invalid response")
            ),
            "remote" => assert!(
                format!("{:#}", out.as_ref().unwrap_err())
                    .contains("UnsupportedFeature: not an admission refusal")
            ),
            "preflight" => assert!(
                out.as_ref()
                    .unwrap_err()
                    .to_string()
                    .contains("unique canonical opaque parts")
            ),
            "cap" if method == "estimate_input" => assert_eq!(out.as_ref().unwrap(), &valid),
            "timeout" | "cap" => {
                assert!(format!("{:#}", out.as_ref().unwrap_err()).contains("timed out"));
                marker_is(&marker, "canceled").await;
            }
            _ => unreachable!(),
        };
        match out {
            Ok(value) => value.to_string(),
            Err(error) => format!("{error:#}"),
        }
    };
    // An invalid decoded response resets the component. In every other
    // case a subsequent normal call must run on the same worker.
    assert_eq!(
        adapter.complete(request("external")).await.unwrap(),
        response()
    );
    let pids = std::fs::read_to_string(&pid_marker)
        .unwrap()
        .lines()
        .count();
    assert_eq!(
        pids,
        if matches!(case, "shape" | "semantic") {
            2
        } else {
            1
        },
        "{method}: {case}"
    );
    let rows = std::fs::read_to_string(&wire).unwrap_or_default();
    if matches!(case, "unsupported" | "preflight") {
        assert!(rows.is_empty());
    } else {
        let params = if method == "estimate_input" {
            json!(req)
        } else {
            Value::Null
        };
        assert_eq!(
            serde_json::from_str::<Value>(&rows).unwrap(),
            json!([method, params])
        );
    }
    format!("OUT|{method}|{case}|{pids}|{output}|{}", rows.trim())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn arch138_metadata_outcomes() {
    let mut rows = vec![];
    for case in [
        "ok",
        "null",
        "unsupported",
        "remote",
        "shape",
        "semantic",
        "drop",
        "timeout",
        "cap",
    ] {
        let (catalog, quota, estimate) = tokio::join!(
            probe_case("catalog", case),
            probe_case("quota", case),
            probe_case("estimate_input", case)
        );
        rows.extend([catalog, quota, estimate]);
    }
    rows.push(probe_case("estimate_input", "preflight").await);
    println!();
    for row in rows {
        println!("{row}");
    }
}
