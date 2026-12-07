use std::{collections::{BTreeMap,BTreeSet},path::Path};
use anyhow::{Result,ensure};
use serde::Deserialize;
use serde_json::Value;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Template {
    pub id: String,
    pub title: String,
    pub description: String,
    pub module_id: String,
    pub module_config: Value,
    pub env_allowlist: Vec<String>,
    #[serde(default)]
    pub auth: Option<Authentication>,
}

/// Management argv owned by the installed module, outside the model protocol.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Authentication {
    pub command: Vec<String>,
    pub credential_file_key: String,
}

impl Authentication {
    fn validate(&self) -> Result<()> {
        ensure!(
            !self.command.is_empty()
                && self.command.len() <= 16
                && self.command.iter().all(|arg| {
                    !arg.is_empty() && arg.len() <= 1024 && !arg.chars().any(char::is_control)
                })
                && !self.credential_file_key.is_empty()
                && !self.credential_file_key.chars().any(char::is_control),
            "Неверная команда авторизации модуля"
        );
        Ok(())
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ModuleManifest {
    pub id: String,
    pub version: String,
    pub command: Vec<String>,
    pub exports: BTreeMap<String, Vec<String>>,
    pub sha256: String,
    #[serde(default)]
    pub icon: Option<String>,
    #[serde(default)]
    pub model_connections: Vec<Template>,
}

impl ModuleManifest {
    pub(crate) fn validate_connections(&self) -> Result<()> {
        let mut seen = BTreeSet::new();
        for template in &self.model_connections {
            identity(&template.id)?;
            identity(&template.module_id)?;
            ensure!(
                seen.insert(&template.id),
                "Повтор варианта подключения: {}",
                template.id
            );
            if let Some(auth) = &template.auth {
                auth.validate()?;
            }
            ensure!(
                !template.title.trim().is_empty(),
                "У варианта подключения нет названия"
            );
            ensure!(
                template.module_config.is_object(),
                "Параметры подключения должны быть объектом"
            );
            ensure!(
                self.exports
                    .get("model")
                    .is_some_and(|ids| ids.iter().any(|id| id == "*" || id == &template.module_id)),
                "Вариант подключения не объявлен в экспортах пакета"
            );
        }
        Ok(())
    }
}

fn identity(id: &str) -> Result<()> {
    ensure!(
        !id.is_empty() && id.trim() == id && id != "*" && !id.chars().any(char::is_control),
        "Укажите непустое имя подключения без управляющих символов"
    );
    Ok(())
}

pub(crate) fn module_icon(value: Option<&str>, directory: &Path) -> Option<String> {
    let value = value.filter(|value| !value.is_empty())?;
    let path = Path::new(value);
    if !path.is_absolute()
        && !value.contains(':')
        && (value.contains('/') || value.ends_with(".svg") || value.ends_with(".png"))
    {
        Some(directory.join(path).to_string_lossy().into_owned())
    } else {
        Some(value.to_owned())
    }
}

