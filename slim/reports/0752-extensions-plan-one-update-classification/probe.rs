// Directly examine private compaction that the visible wire cannot observe.
mod model;
use proteus_extension::{Value, ValueExt, json};

fn request(name: Option<Value>, status: Option<Value>, effective: Option<Value>) -> Value {
    let mut tool = json!({
        "args":{"plan":[{"step":"original","status":"pending"}]},
        "side":"keep",
        "call_id":"fixture",
    });
    for (key, value) in [("name",name), ("status",status), ("effective_args",effective)] {
        if let Some(v) = value {
            tool[key] = v;
        }
    }
    tool
}

fn main() {
    let names = [Some(json!("update_plan")), Some(json!("update_plan ")), Some(json!(17)), None];
    let statuses = [
        Some(json!("done")), Some(json!("running")), Some(json!("failed")), Some(json!("denied")),
        Some(json!("interrupted")), Some(json!("pending")), Some(json!("completed")), Some(json!("")),
        Some(json!("неизвестно")), Some(json!(false)), Some(json!({"future":1})), Some(Value::Null),
        None,
    ];
    let inputs = [
        (None, Some("original")), (Some(Value::Null),Some("original")),
        (Some(json!({"plan":[{"step":"effective","status":"pending"}]})),Some("effective")),
        (Some(json!(r#"{"plan":[{"step":"encoded","status":"pending"}]}"#)),Some("encoded")),
        (Some(json!("")),None), (Some(json!(false)),None),
        (Some(json!({"plan":[]})),None), (Some(json!(37)),None),
    ];
    let base = json!({"role":"assistant","tool":{"name":"update_plan","status":"done",
                 "args":{"plan":[{"step":"earlier","status":"pending"}]}}});
    for name in &names {
        for status in &statuses {
            for (effective, chosen) in &inputs {
                let tool = request(name.clone(), status.clone(), effective.clone());
                let name = name.as_ref().and_then(Value::as_str);
                let status = status.as_ref().and_then(Value::as_str);
                let is_plan = name == Some("update_plan");
                let accepted = is_plan && status == Some("done");
                let keep = is_plan && effective.as_ref().is_some_and(|v| !v.is_null());
                let erase = is_plan && matches!(status, Some("failed" | "denied" | "interrupted"));
                for running in [false,true] {
                    for boundary in [false,true] {
                        let marker = json!({"role":"user", "text":"turn boundary"});
                        let mut rows = vec![base.clone()];
                        if boundary { rows.push(marker.clone()); }
                        rows.push(json!({"role":"assistant","tool":tool,"untouched":[1]}));
                        assert_eq!(model::accepted_plan_update(rows.last().unwrap().at("tool")),
                                   accepted, "accepted status");
                        let mut expected = rows.clone();
                        if erase {
                            expected.last_mut().unwrap()["tool"] = Value::Null;
                        } else if keep {
                            expected.last_mut().unwrap()["tool"]["args"] = Value::Null;
                        }
                        model::compact_plan_inputs(&mut rows);
                        assert_eq!(rows, expected, "retention");
                        let wanted = if accepted || (is_plan && status==Some("running") && running) {
                            *chosen
                        } else {
                            (!boundary).then_some("earlier")
                        };
                        #[cfg(stock_lookup)]
                        let turn = model::CurrentTool::default().find(&rows, 1, running).snapshot();
                        #[cfg(not(stock_lookup))]
                        let turn = model::CurrentTool::default().find(&rows, running).snapshot();
                        let label = turn.as_ref().map(|snapshot| snapshot.steps[0].text.as_ref());
                        assert_eq!(label,wanted,"live selection");
                        println!("{}",json!([rows,accepted,running,wanted]));
                    }
                }
            }
        }
    }
}
