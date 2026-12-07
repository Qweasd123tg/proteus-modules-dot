//! Exact exercised bodies from Desktop install.rs; unused branches use harness stubs.
mod component;
mod plugin {
    pub(super) fn name(_: &str) -> anyhow::Result<String> {
        unreachable!("catalog template oracle does not install Agent Plugins")
    }
}
use std::path::Path;
use anyhow::{Result, ensure};
use proteus_contracts::domain::ConfiguredMcpServerConfig;
use super::{Installed, Locations, Source, Target, key, schema::{self, Catalog, Entry, Kind}};
use crate::packages::Contents;

/// Runs on a worker thread; source packages are built before any installation is replaced.
pub fn prepare(
    locations: &Locations,
    source: &Source,
    catalog: &Catalog,
    entry: &Entry,
    previous: Option<&Installed>,
    profile: &Path,
    taken_extensions: &[String],
) -> Result<Installed> {
    let entry = if entry.source.is_some() {
        catalog
            .entries
            .iter()
            .find(|current| current.id == entry.id && current.kind == entry.kind)
            .ok_or_else(|| anyhow::anyhow!("Запись изменилась; обновите выбор"))?
    } else {
        entry
    };
    let dir = schema::directory(&catalog.root, entry)?;
    let files = if entry.source.is_some() {
        super::build::prepare(locations, source, catalog, entry)?
    } else {
        Contents::folder(&dir)?
    };
    let target = match entry.kind {
        Kind::ProcessModule => component::prepare(locations, entry, &files)?,
        Kind::McpServer => {
            let server: ConfiguredMcpServerConfig =
                serde_json::from_str(files.text("server.json")?)?;
            ensure!(
                !server.name.trim().is_empty() && !server.command.trim().is_empty(),
                "Нужны имя и команда MCP-сервера"
            );
            ensure!(
                server.cwd.as_ref().is_none_or(|path| path.is_absolute()),
                "cwd сервера должен быть абсолютным; для файлов сервера используйте Agent Plugin"
            );
            Target::Mcp { server }
        }
        Kind::ClientExtension | Kind::Skill | Kind::AgentPlugin => {
            let (root, id) = match entry.kind {
                Kind::ClientExtension => {
                    let manifest =
                        crate::declarative::manifest::parse(files.text("extension.json")?)?;
                    ensure!(
                        manifest.id == entry.id,
                        "id каталога должен совпадать с extension.json"
                    );
                    let managed = previous.is_some_and(|old| matches!(&old.target, Target::Folder { path } if *path == locations.extensions.join(&entry.id)));
                    ensure!(
                        managed || !taken_extensions.contains(&entry.id),
                        "Имя расширения занято"
                    );
                    (&locations.extensions, entry.id.clone())
                }
                Kind::Skill => {
                    ensure!(
                        !files.text("SKILL.md")?.trim().is_empty(),
                        "Пустой SKILL.md"
                    );
                    (&locations.skills, entry.id.clone())
                }
                Kind::AgentPlugin => {
                    plugin::name(files.text("plugin.json")?)?;
                    let reusable = previous
                        .filter(|old| old.version == entry.version)
                        .and_then(|old| match &old.target {
                            Target::Folder { path }
                                if path.parent() == Some(locations.plugins.as_path())
                                    && path.is_dir() =>
                            {
                                path.file_name().and_then(|name| name.to_str())
                            }
                            _ => None,
                        });
                    // Discarded drafts may leave an unreferenced version on disk.
                    // A fresh installation never overwrites or adopts it silently.
                    let id = reusable.map(str::to_string).unwrap_or_else(|| {
                        format!(
                            "{}-{}-{}",
                            source.key(),
                            key(&entry.id),
                            uuid::Uuid::new_v4()
                        )
                    });
                    (&locations.plugins, id)
                }
                Kind::McpServer | Kind::ProcessModule => unreachable!(),
            };
            let path = root.join(&id);
            let managed = previous.is_some_and(
                |old| matches!(&old.target, Target::Folder { path: old } if *old == path),
            );
            // An existing immutable plugin version may only be reused by its receipt.
            if !(entry.kind == Kind::AgentPlugin && managed && path.exists()) {
                if entry.kind == Kind::ClientExtension {
                    files.install_checked(root, &id, managed, |dir| {
                        crate::declarative::manifest::load(dir).map(|_| ())
                    })?;
                } else {
                    files.install(root, &id, managed)?;
                }
            }
            Target::Folder { path }
        }
    };
    Ok(Installed {
        source: source.clone(),
        entry: entry.id.clone(),
        version: entry.version.clone(),
        kind: entry.kind,
        profile: matches!(
            entry.kind,
            Kind::McpServer | Kind::AgentPlugin | Kind::ProcessModule
        )
        .then(|| profile.to_owned()),
        target,
    })
}

