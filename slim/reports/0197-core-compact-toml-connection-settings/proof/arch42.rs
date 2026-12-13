//! Temporary child of config_builder::tests, Linux. Only file persistence, no runtime.
use super::*;
use crate::core::{config_reference, config_selection, physical_config_path};
use crate::domain::ConfiguredMcpServerConfig as Entry;
use anyhow::Context as _;
use serde_json::json;
use std::{fs, io::Write, os::unix::fs::PermissionsExt};

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    name: String,
    ext: String,
    text: String,
    path: Vec<String>,
    operation: String,
}

fn inert(rows: &[Entry]) {
    for e in rows {
        assert!(!e.enabled && e.command == "/dev/null" && e.cwd.is_none());
        assert!(e.args.is_empty() && e.environment.env.is_empty());
        assert!(e.environment.env_allowlist.is_empty());
    }
}

fn disk(file: &Path) -> Result<String> {
    assert_eq!(fs::metadata(file)?.permissions().mode() & 0o777, 0o640);
    assert_eq!(fs::read_dir(file.parent().unwrap())?.count(), 1);
    Ok(fs::read_to_string(file)?)
}

async fn save(path: &Path, c: &AppConfig) -> Result<()> {
    inert(&c.tools.mcp_servers);
    assert!(c.tools.enabled.is_empty() && c.addons.plugins.is_empty() && c.components.is_empty());
    c.validate_semantics()?;
    let target = config_builder_target_path(Some(path))
        .context("config target is not available")?;
    assert_eq!(physical_config_path(&target), physical_config_path(path));
    assert_eq!(config_selection(&target)?, config_selection(path)?);
    if !physical_config_path(&target)
        .extension()
        .is_some_and(|extension| extension == "json")
    {
        validate_module_config_toml(&c.module_config)?;
    }
    // No component changes, no catalogue proposal, empty model-slot delta.
    persist_config_builder_with_components(&target, c, &BTreeSet::new(), None, Some(&[])).await
}

#[tokio::test]
async fn disabled_settings_files() -> Result<()> {
    let (seed, cases): (Vec<Entry>, Vec<Case>) = serde_json::from_str(include_str!("arch42.json"))?;
    assert_eq!((seed.len(), cases.len()), (2, 96));
    inert(&seed);
    let mut out = fs::File::create_new("observations.jsonl")?;
    let mut refusals = fs::File::create_new("refusals.jsonl")?;
    for c in cases {
        let dir = tempfile::tempdir()?;
        assert!(matches!(c.ext.as_str(), "json" | "toml"));
        let file = dir.path().canonicalize()?.join(format!("profile.{}", c.ext));
        fs::write(&file, &c.text)?;
        fs::set_permissions(&file, fs::Permissions::from_mode(0o640))?;
        let mut selected = file.clone();
        for role in &c.path {
            selected = config_reference(&selected, role)?;
        }
        assert_eq!(physical_config_path(&selected), file);
        assert_eq!(config_selection(&selected)?, c.path);
        let _guard = path_lock(&selected)?.lock_owned().await;
        let mut state = AppConfig::load(Some(&selected)).await?;
        let entries = &mut state.tools.mcp_servers;
        if c.operation == "fill" {
            assert!(entries.is_empty());
            entries.clone_from(&seed);
        } else {
            assert_eq!(*entries, seed);
            match c.operation.as_str() {
                "unchanged" => {}
                "other-field" => state.addons.disabled_skills = vec!["fixture-disabled".into()],
                "reverse" => entries.reverse(),
                "second" => {
                    entries.remove(0);
                }
                "edit" => {
                    entries[1].timeout_ms = Some(9911);
                    entries[0].metadata["detail"]["note"] = json!("новая метка");
                }
                "clear" => entries.clear(),
                _ => panic!("unknown fixture {}", c.name),
            }
        }
        // A missing selection must never redirect a write to the enclosing source.
        let absent = config_reference(&selected, "absent")?;
        let read_error = AppConfig::load(Some(&absent)).await.unwrap_err().to_string();
        assert_eq!(disk(&file)?, c.text);
        // Independent writer refusal, not a continuation of the failed load.
        let write_error = save(&absent, &state).await.unwrap_err().to_string();
        assert_eq!(disk(&file)?, c.text);
        let mut metadata_error = None;
        if c.ext == "toml" && c.operation == "unchanged" {
            let mut invalid = state.clone();
            invalid.tools.mcp_servers[0].metadata = json!([null]);
            let err = save(&selected, &invalid).await.unwrap_err();
            assert_eq!(err.to_string(), "addon settings cannot be represented as TOML");
            metadata_error = Some(err.to_string());
            assert_eq!(disk(&file)?, c.text);
        }
        writeln!(refusals, "{}", json!([c.name, read_error, write_error, metadata_error]))?;
        let mut passes = Vec::new();
        for _ in 0..2 {
            save(&selected, &state).await?;
            let raw = disk(&file)?;
            let loaded = AppConfig::load(Some(&selected)).await?;
            inert(&loaded.tools.mcp_servers);
            assert!(loaded.tools.enabled.is_empty());
            assert_eq!(loaded.tools.owners, state.tools.owners);
            assert_eq!(loaded.addons, state.addons);
            assert_eq!(disk(&file)?, raw);
            passes.push(json!([raw, loaded.tools.mcp_servers]));
            state = loaded;
        }
        writeln!(out, "{}", json!([c.name, passes]))?;
    }
    Ok(())
}
