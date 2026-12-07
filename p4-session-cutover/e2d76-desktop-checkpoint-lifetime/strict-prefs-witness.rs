pub use proteus_tabs as tabs;
mod conversations { use std::path::PathBuf; use serde::{Serialize, Deserialize};
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SavedProteusSelection {
    pub(crate) workspace: PathBuf,
    pub(crate) session_dir: PathBuf,
    pub(crate) session_id: uuid::Uuid,
}

impl PartialEq for SavedProteusSelection {
    fn eq(&self, other: &Self) -> bool {
        self.session_id == other.session_id
            && self.workspace.as_os_str() == other.workspace.as_os_str()
            && self.session_dir.as_os_str() == other.session_dir.as_os_str()
    }
}
impl Eq for SavedProteusSelection {}
}
mod preferences { use std::path::PathBuf; use serde::{Serialize, Deserialize};
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TabWorkspace {
    pub workspace: PathBuf,
    pub profile: Option<String>,
}


use std::path::Path;
use anyhow::{Context as _, Result, anyhow};

// Real layout/semantic methods below; visual settings types stand in only.
#[derive(Default, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub(crate) struct Preferences {
    pub tabs: crate::tabs::ChatSpaces,
    pub tabs_workspace: Option<TabWorkspace>,
    view: FixtureSettings,
    hints: FixtureSettings,
    fonts: FixtureSettings,
    sidebar: FixtureSettings,
    shortcuts: FixtureSettings,
    visual_configs: FixtureSettings,
}

#[derive(Default, Deserialize)]
#[serde(default, deny_unknown_fields)]
struct FixtureSettings {}
impl FixtureSettings {
    fn validate(&self) -> Result<()> { Ok(()) }
}

fn parse_pilot(text: &str, path: &Path) -> Result<Preferences> {
    let preferences = serde_json::from_str(text)
        .with_context(|| format!("invalid pilot preferences in {}", path.display()))?;
    validate_loaded(preferences, path)
}

fn validate_loaded(preferences: Preferences, path: &Path) -> Result<Preferences> {
    preferences
        .tabs
        .validate()
        .map_err(|error| anyhow!("invalid tab layout in {}: {error}", path.display()))?;
    preferences
        .view
        .validate()
        .with_context(|| format!("invalid view sizes in {}", path.display()))?;
    preferences
        .hints
        .validate()
        .with_context(|| format!("invalid tooltip settings in {}", path.display()))?;
    preferences
        .fonts
        .validate()
        .with_context(|| format!("invalid fonts in {}", path.display()))?;
    preferences
        .sidebar
        .validate()
        .with_context(|| format!("invalid side panel in {}", path.display()))?;
    preferences
        .shortcuts
        .validate()
        .with_context(|| format!("invalid shortcuts in {}", path.display()))?;
    preferences.visual_configs.validate()?;
    Ok(preferences)
}

#[path = "../partial/src/preferences/tab_stamps.rs"] pub mod tab_stamps;
}
mod ui {
    use crate::conversations::SavedProteusSelection;
    // Scope-only stand-in: Rust witness construction is tested by the producer lane.
    pub(crate) struct AdmittedCatalogSelection(SavedProteusSelection);
    impl AdmittedCatalogSelection {
        pub(crate) fn selection(&self) -> &SavedProteusSelection { &self.0 }
    }
}

const APP_ID: &str = "dev.proteus.native";
