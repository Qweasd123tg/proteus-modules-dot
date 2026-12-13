// External test-only module placed in config_builder::tests, with independently
// generated synthetic JSON/TOML fixtures. No provider or workflow invocation.
use super::*;
use proteus_contracts::app_protocol::http::SetConfigBuilderRequest;
use serde_json::json;
use std::io::Write;

async fn write(path: &Path, post: Value) -> Result<Value> {
    let req: SetConfigBuilderRequest = serde_json::from_value(post)?;
    let model_delta = persistence::model_settings_delta(&req);
    let _lock = transaction::path_lock(path)?.lock_owned().await;
    let mut next = AppConfig::load(Some(path)).await?;
    if let Some(expected) = &req.expected_models {
        anyhow::ensure!(
            req.models.is_some(),
            "expected_models requires a model catalogue replacement"
        );
        anyhow::ensure!(
            models::presets_match(&next, expected),
            "model catalogue changed; refresh settings before saving"
        );
    }
    let model_edits = models::proposal(&next, req.model, req.models, req.role_models)?;
    if let Some(edits) = &model_edits {
        if matches!(edits.selected, Some(None)) {
            anyhow::ensure!(
                AppConfig::inherited_model_choice_key(path)?.is_none(),
                "cannot remove an inherited model selection from an additive include wrapper"
            );
        }
        next = AppConfig::load_with_settings_edits(path, Some(edits), None).await?;
    }
    let mut touched =
        component_packages::apply(&mut next, req.component_packages, path.parent().unwrap())?;
    for (slot, values) in req.module_config {
        next.module_config.insert(slot, values);
    }
    if let Some(tools) = req.tools_enabled {
        next.tools.enabled = tools;
    }
    touched.extend(model_connections::remove(
        &mut next,
        path,
        &req.remove_model_connections,
    )?);
    next.validate_semantics()?;
    let target = config_builder_target_path(Some(path)).unwrap();
    if crate::core::physical_config_path(&target)
        .extension()
        .is_some_and(|s| s != "json")
    {
        validate_module_config_toml(&next.module_config)?;
    }
    persist_config_builder_with_components(
        &target,
        &next,
        &touched,
        model_edits.as_ref().and_then(|m| m.presets.as_ref()),
        model_delta.as_deref(),
    )
    .await?;
    Ok(view(&next))
}
fn view(c: &AppConfig) -> Value {
    json!({"source":models::source_choice(c),"effective":c.active_provider,"tools":c.tools.enabled,
         "roles":c.model_source.roles.iter().map(|r|json!([r.name,r.model,r.editable,r.child_choice])).collect::<Vec<_>>(),
         "providers":c.providers,"permissions":c.permissions.mode, "module_config":c.module_config,"components":c.components})
}
async fn cold(path: &Path) -> Value {
    match AppConfig::load(Some(path)).await {
        Ok(c) => view(&c),
        Err(e) => json!({"error":format!("{e:#}")}),
    }
}
#[tokio::test]
async fn arch34_writer_matrix() {
    let dir = PathBuf::from(std::env::var_os("ARCH34_LAB").unwrap());
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(dir.join("results.jsonl"))
        .unwrap();
    for line in std::fs::read_to_string(dir.join("cases.jsonl"))
        .unwrap()
        .lines()
    {
        let row: Value = serde_json::from_str(line).unwrap();
        let mut root = dir.join(row["file"].as_str().unwrap());
        assert!(root.canonicalize().unwrap().starts_with(&dir));
        let path = root.clone();
        for name in row["selector"].as_array().unwrap() {
            root = crate::core::config_reference(&root, name.as_str().unwrap()).unwrap();
        }
        let original = std::fs::read(&path).unwrap();
        let before = cold(&root).await;
        let result = write(&root, row["post"].clone())
            .await
            .unwrap_or_else(|e| json!({"error":format!("{e:#}")}));
        let saved = std::fs::read(&path).unwrap();
        let data = json!({"case":row["case"],"before":before,"proposal":result,"same_bytes":saved==original,"child":cold(&root).await,"root":cold(&path).await});
        writeln!(file, "{data}").unwrap();
    }
}
