#[path = "packages/model/src/popup.rs"]
mod popup;
#[allow(dead_code)]
#[path = "packages/model/src/settings.rs"]
mod settings;

use proteus_extension::{FIXTURE_SETTING_COMPARISONS, Host, Value, json};
use std::{env, sync::atomic::Ordering::Relaxed};

fn main() {
    let rows = 160;
    let settings = (0..rows)
        .map(|i| {
            json!({"id":format!("fixture-{i}"),"name":"item","control":{
                "type":"select","value":"a","options":[{"value":"a","name":"A"}]
            }})
        })
        .collect::<Vec<Value>>();
    let mut host = Host::default();
    host.state = Some(json!({"config":{"session_settings":settings}}));
    let rendered = popup::render(&host, false);
    assert_eq!(rendered["children"].as_array().unwrap().len(), rows + 1);
    let visits = FIXTURE_SETTING_COMPARISONS.load(Relaxed);
    let expected = if env::args().nth(1).as_deref() == Some("indexed") {
        0
    } else {
        rows * (rows + 1) / 2
    };
    println!("search_comparisons={visits}");
    assert_eq!(visits, expected, "extra-setting lookup comparisons");
}
