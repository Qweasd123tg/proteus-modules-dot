//! Strict index, with per-entry diagnostics so one broken item does not
//! hide the rest of a catalog. Paths are always relative to the checkout.

use std::{
    collections::{BTreeMap, HashSet},
    io::Read,
    path::{Component, Path, PathBuf},
};

use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};

pub const INDEX: &str = "proteus-catalog.json";
const MAX_DOCUMENT_BYTES: u64 = 512 * 1024;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    ProcessModule,
    ClientExtension,
    AgentPlugin,
    Skill,
    McpServer,
}

impl Kind {
    pub fn title(self) -> &'static str {
        match self {
            Self::ProcessModule => "Модуль",
            Self::ClientExtension => "Расширение клиента",
            Self::AgentPlugin => "Agent Plugin",
            Self::Skill => "Skill",
            Self::McpServer => "MCP-сервер",
        }
    }
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Category {
    pub id: String,
    pub title: String,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    pub id: String,
    pub kind: Kind,
    pub title: String,
    #[serde(default)]
    pub description: String,
    pub category: String,
    pub version: String,
    pub path: PathBuf,
    /// A buildable source workspace, never an installable package folder.
    #[serde(default)]
    pub source: Option<SourcePackage>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SourcePackage {
    pub path: PathBuf,
    /// Explicit argv executed in the exported workspace for installation.
    pub build: Vec<String>,
    /// ZIP produced by `build`, relative to the source workspace. Missing for
    /// source-only entries which can still be downloaded for a manual build.
    #[serde(default)]
    pub artifact: Option<PathBuf>,
    #[serde(default)]
    pub requirements: Vec<String>,
}

impl SourcePackage {
    pub fn command(&self) -> String {
        self.build
            .iter()
            .map(|arg| {
                if !arg.is_empty()
                    && arg
                        .bytes()
                        .all(|byte| byte.is_ascii_alphanumeric() || b"-._/:=".contains(&byte))
                {
                    arg.clone()
                } else {
                    format!("'{}'", arg.replace('\'', "'\\''"))
                }
            })
            .collect::<Vec<_>>()
            .join(" ")
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Index {
    pub format: u32,
    pub title: String,
    pub categories: Vec<Category>,
    pub entries: Vec<serde_json::Value>,
}

#[derive(Clone)]
pub struct Catalog {
    pub root: PathBuf,
    /// Frozen Git snapshot selected by the user, assigned by the Git loader.
    pub revision: Option<String>,
    pub title: String,
    pub categories: Vec<Category>,
    pub entries: Vec<Entry>,
    pub problems: Vec<String>,
}

pub fn slug(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 64
        && !id.starts_with('-')
        && id
            .bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-')
}

/// Reject absolute paths, parent traversal and repository metadata.
pub fn relative(path: &Path) -> Result<()> {
    ensure!(!path.as_os_str().is_empty(), "Пустой путь");
    ensure!(
        path.components().all(|part| match part {
            Component::Normal(name) => name != ".git",
            Component::CurDir => true,
            _ => false,
        }),
        "Путь должен оставаться внутри каталога: {}",
        path.display()
    );
    Ok(())
}

pub fn directory(root: &Path, entry: &Entry) -> Result<PathBuf> {
    relative(&entry.path)?;
    let root = root.canonicalize()?;
    let path = root.join(&entry.path).canonicalize()?;
    ensure!(
        path.starts_with(&root) && path.is_dir(),
        "Папка выходит за пределы каталога"
    );
    Ok(path)
}

