// Native A/B probe. Compile the whole production library as this single binary;
// no mock model loader or alternate normalizer, and no runtime is launched.

use crate::core::{AppConfig, ModelSourceEdits};
use serde_json::Value as Json;
use std::io::BufRead as _;

async fn load_case(row: &Json) -> anyhow::Result<AppConfig> {
    let path = std::path::Path::new(row["path"].as_str().unwrap());
    let edits = row.get("edit").map(|edit| ModelSourceEdits {
        selected: edit
            .get("selected")
            .map(|value| serde_json::from_value(value.clone()).unwrap()),
        presets: edit
            .get("presets")
            .map(|value| serde_json::from_value(value.clone()).unwrap()),
        roles: edit
            .get("roles")
            .map(|value| serde_json::from_value(value.clone()).unwrap())
            .unwrap_or_default(),
    });
    let modes = row
        .get("modes")
        .map(|m| serde_json::from_value(m.clone()).unwrap());
    if edits.is_none() && modes.is_none() {
        AppConfig::load(Some(path)).await
    } else {
        AppConfig::load_with_settings_edits(path, edits.as_ref(), modes.as_ref()).await
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() {
    for line in std::io::stdin().lock().lines() {
        let row: Json = serde_json::from_str(&line.unwrap()).unwrap();
        let result = match load_case(&row).await {
            Ok(config) => {
                let source = &config.model_source;
                let roles: Vec<_> = source
                    .roles
                    .iter()
                    .map(|role| {
                        (
                            &role.name,
                            &role.model,
                            role.editable,
                            role.child_choice,
                            &role.description,
                        )
                    })
                    .collect();
                // Model and mode provenance intentionally do not participate in serde.
                serde_json::json!({
                    "case": row["case"],
                    "effective": &config,
                    "unserialized_model": format!("{source:?}"),
                    "unserialized_behavior": format!("{:?}", config.behavior_source),
                    "saved_choice": source.choice,
                    "has_choice_metadata": source.choice.is_some(),
                    "choice_writable": source.choice_writable,
                    "resolved_choice": source.resolved_choice,
                    "catalogue_writable": source.catalogue_writable,
                    "direct_roles": roles,
                    "behavior_writable": config.behavior_source.writable,
                })
            }
            Err(error) => serde_json::json!({"case": row["case"],"error":format!("{error:#}")}),
        };
        println!("{}", serde_json::to_string(&result).unwrap());
    }
}
