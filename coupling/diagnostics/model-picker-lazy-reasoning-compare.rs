#[path = "originals/before.rs"]
mod a;
#[path = "originals/after.rs"]
mod b;
#[allow(dead_code)]
#[path = "packages/model/src/settings.rs"]
mod settings;

use proteus_extension::{Host, Value, json};

fn main() {
    let capabilities = [
        "widgets.steps.state.v1",
        "widgets.picker.v4",
        "widgets.popup_layout.v1",
        "widgets.steps.empty_label.v1",
    ];
    let controls = [
        json!([]),
        json!([{"value":"effort:low","name":"Low"}]),
        json!([{"value":"effort:low","name":"Low"},{"value":"effort:high","name":"High"}]),
        json!([{"value":"_default","name":"auto"},{"value":"effort:low","name":"first"},
            {"value":"effort:low","name":"same"},{"value":17,"name":"bad"},{"value":"effort:high","name":"High"}]),
    ];
    let modes = [
        Value::Null,
        json!("_default"),
        json!("effort:low"),
        json!("effort:missing"),
    ];
    let mut pairs = 0;
    for bits in 0..(1 << capabilities.len()) {
        for model_info in 0..4 {
            for options in &controls {
                for current in &modes {
                    for extra in [false, true] {
                        for pending in [false, true] {
                            let mut host = Host::default();
                            host.session = Some("/fixture".into());
                            host.features.insert("session.settings.v1".into());
                            for (i, cap) in capabilities.iter().enumerate() {
                                if bits & (1 << i) != 0 {
                                    host.features.insert((*cap).into());
                                }
                            }
                            let catalog_rows = json!([
                                {"provider":"fixture","name":"M","label":"Модель", "reasoning_efforts":["low","high"],
                                    "default_reasoning_effort":"high"},
                                {"provider":"other","name":"N","label":"Новая", "reasoning_efforts":[42,"","low","low","high"],
                                    "default_reasoning_effort":"high", "hidden":true}
                            ]);
                            let model_choices = if model_info == 0 {
                                json!([])
                            } else {
                                json!([{"value":"M","name":"M"}])
                            };
                            let mut session = vec![
                                json!({"id":"model","control":{"type":"select","value":"M","options":model_choices}}),
                                json!({"id":"reasoning_effort","control":{"type":"select","value":current,"options":options}}),
                            ];
                            if extra {
                                session.push(json!({"id":"extra","name":"Mode","control":{
                                    "type":"select","value":"auto","options":[{"value":"auto","name":"Auto"}]
                                }}));
                            }
                            host.state = Some(json!({"config":{
                                "session_settings":session,
                                "model":{"provider":"fixture","name":"M"},
                                "model_options":if model_info==3 {catalog_rows} else {json!([])},
                                "model_catalog_error":if model_info <= 1 {"fixture error"} else {""}
                            }}));
                            if pending {
                                host.set_session("model", json!({"provider":"other","model":"N"}))
                                    .unwrap();
                            }
                            for route in [false, true] {
                                assert_eq!(
                                    a::render(&host, route).to_string(),
                                    b::render(&host, route).to_string(),
                                    "bits={bits} model_info={model_info} pending={pending} route={route}"
                                );
                                pairs += 1;
                            }
                        }
                    }
                }
            }
        }
    }
    println!("{pairs} identical model view frames");
}
