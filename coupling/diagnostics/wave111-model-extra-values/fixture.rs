#[path = "packages/model/src/popup.rs"]
mod popup;
// Some helpers also serve main.rs command routing, which this display fixture never calls.
#[allow(dead_code)]
#[path = "packages/model/src/settings.rs"]
mod settings;

use proteus_extension::{Host, Value, json};
use std::{env, hint::black_box, time::Instant};

fn setting(id: &str, kind: &str, chosen: Value) -> Value {
    json!({"id":id,"name":"Вид 🧪","control":{"type":kind,"value":chosen,
        "options":[{"value":null,"name":"none"},{"value":"a","name":"A"},
            {"value":"b","name":"B"},{"value":{"x":3},"name":"complex"}]}})
}

fn host_with(rows: Vec<Value>) -> Host {
    let mut host = Host::default();
    host.state = Some(json!({"config":{"session_settings":rows}}));
    host.session = Some("/synthetic".into());
    host.features.insert("session.settings.v1".into());
    host
}

fn assert_widget(host: &Host, widget: &Value) {
    for row in widget["children"].as_array().unwrap() {
        let Some(action) = row["action"]
            .as_str()
            .and_then(|action| action.strip_prefix("setting:"))
        else {
            continue;
        };
        let effective = host.setting_value_ref(action).unwrap_or(&Value::Null);
        let shown = row["options"].as_array().unwrap();
        for option in shown {
            assert_eq!(
                option["selected"].as_bool(),
                Some(&option["value"] == effective),
                "{action}"
            );
        }
    }
}

fn oracle() {
    let options = [Value::Null, json!("a"), json!("b"), json!({"x":3})];
    for mask in 0..16 {
        for (i, first) in options.iter().enumerate() {
            for (j, later) in options.iter().enumerate() {
                let mut rows = vec![setting("mode", "select", json!("a"))];
                if mask & 1 > 0 {
                    rows.push(setting("fixture-main", "slider", json!("b")));
                }
                rows.push(setting("fixture-main", "select", first.clone()));
                if mask & 2 > 0 {
                    rows.push(setting("fixture-extra", "select", Value::Null));
                }
                if mask & 4 > 0 {
                    rows.push(setting("fixture-main", "select", later.clone()));
                }
                if mask & 8 > 0 {
                    rows.push(setting("", "select", later.clone()));
                    rows.push(setting("", "select", first.clone()));
                }
                let mut host = host_with(rows);
                for next in [
                    None,
                    Some(Value::Null),
                    Some(json!("b")),
                    Some(json!({"x":3})),
                ] {
                    if let Some(value) = next {
                        host.set_session("fixture-main", value).unwrap();
                    }
                    for models_open in [false, true] {
                        let result = popup::render(&host, models_open);
                        assert_widget(&host, &result);
                        println!("WIDGET {mask} {i} {j} {models_open} {result}");
                    }
                }
            }
        }
    }
}

fn bench() {
    for count in [1, 2, 4, 8, 64, 256] {
        let host = host_with(
            (0..count)
                .map(|i| setting(&format!("fixture-{i}"), "select", json!("a")))
                .collect(),
        );
        for _ in 0..5 {
            let _ = black_box(popup::render(&host, false));
        }
        let iterations = 12_000usize.div_ceil(count);
        let start = Instant::now();
        let mut total = 0;
        for _ in 0..iterations {
            total += black_box(popup::render(black_box(&host), false))["children"]
                .as_array()
                .unwrap()
                .len();
        }
        println!("{count} {total} {}", start.elapsed().as_nanos());
    }
}

fn main() {
    match env::args().nth(1).as_deref() {
        Some("oracle") => oracle(),
        Some("bench") => bench(),
        _ => panic!("oracle or bench"),
    }
}
