use std::collections::BTreeMap;
use std::ops::RangeInclusive;
use std::sync::Arc;
use std::path::PathBuf;
use anyhow::{Context as _,Result,anyhow,bail};
use serde::{Deserialize,Serialize};
use serde_json::{Map,Value};
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ThemePreference {
    System,
    #[default]
    Dark,
    Light,
}

pub const DEFAULT_DARK_THEME: &str = "Proteus Graphite";
pub const DEFAULT_LIGHT_THEME: &str = "Proteus Light";

/// Colour theme for each appearance, by theme name.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct ThemeNames {
    pub dark: String,
    pub light: String,
}

impl Default for ThemeNames {
    fn default() -> Self {
        Self {
            dark: DEFAULT_DARK_THEME.to_owned(),
            light: DEFAULT_LIGHT_THEME.to_owned(),
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MotionPreference {
    #[default]
    Full,
    Reduced,
    Off,
}

/// When a caption's full title appears in its hover tooltip.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TitleHint {
    #[default]
    Clipped,
    Always,
    Never,
}

impl TitleHint {
    pub const fn shows(self, clipped: bool) -> bool {
        match self {
            Self::Clipped => clipped,
            Self::Always => true,
            Self::Never => false,
        }
    }
}

/// Delay before showing a tooltip after its trigger is entered, in ms.
pub const HINT_SHOW_DELAY: RangeInclusive<u16> = 0..=1000;

/// Appearance and timing of tooltips in a window.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Hints {
    pub show_delay_ms: u16,
    pub title: TitleHint,
    pub description: bool,
    pub shortcut: bool,
}

impl Default for Hints {
    fn default() -> Self {
        Self {
            show_delay_ms: 120,
            title: TitleHint::Clipped,
            description: true,
            shortcut: true,
        }
    }
}

impl Hints {
    pub(crate) fn validate(&self) -> Result<()> {
        if !HINT_SHOW_DELAY.contains(&self.show_delay_ms) {
            return Err(anyhow!(
                "show_delay_ms {} is outside {HINT_SHOW_DELAY:?}",
                self.show_delay_ms
            ));
        }
        Ok(())
    }
}

/// How single-line captions indicate that their text does not fit.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LabelTruncation {
    #[default]
    Fade,
    Ellipsis,
}

/// Stable serialized identifiers; the switch and its position are independent.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TurnField {
    Time,
    Tps,
    Model,
    Cache,
    Input,
    Output,
}

impl TurnField {
    pub const DEFAULT: [Self; 6] = [
        Self::Time,
        Self::Tps,
        Self::Model,
        Self::Cache,
        Self::Input,
        Self::Output,
    ];
}
/// Places for extension widgets in the composer, the top bar and the rail.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BadgePlace {
    ComposerStart,
    ComposerEnd,
    ComposerControlsStart,
    ComposerControlsEnd,
    HeaderStart,
    HeaderEnd,
    RailStart,
    RailEnd,
    Hidden,
}
/// Optional installed families; `None` inherits the theme/interface family.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct FontPreferences {
    pub interface: Option<String>,
    pub chat: Option<String>,
    /// Sent messages and composer; absent inherits the agent chat family.
    pub user_chat: Option<String>,
}

impl FontPreferences {
    pub(crate) fn validate(&self) -> Result<()> {
        for (field, family) in [
            ("interface", &self.interface),
            ("chat", &self.chat),
            ("user_chat", &self.user_chat),
        ] {
            if let Some(family) = family
                && (family.is_empty()
                    || family.len() > 256
                    || family.trim() != family
                    || family.chars().any(char::is_control))
            {
                return Err(anyhow!("invalid {field} font family"));
            }
        }
        Ok(())
    }
}

/// Interface scale steps in percent, for the menu and Ctrl+=/Ctrl+-.
pub const SCALES: [u16; 9] = [75, 80, 90, 100, 110, 125, 150, 175, 200];
/// Base size of interface text and its surrounding controls, px at 100%.
pub const INTERFACE_TEXT: RangeInclusive<u16> = 12..=22;
pub const DEFAULT_INTERFACE_TEXT: u16 = 16;
/// Text size of chat messages and the composer, px at 100%.
pub const CHAT_TEXT: RangeInclusive<u16> = 12..=22;
/// Widest conversation column, px at 100%.
pub const CHAT_WIDTH: RangeInclusive<u16> = 420..=1600;
/// Maximum settings content width, px at 100%.
pub const SETTINGS_WIDTH: RangeInclusive<u16> = 420..=1600;
/// Radius of large surfaces, px at 100%.
pub const SURFACE_RADIUS: RangeInclusive<u16> = 0..=32;


/// Window layout and conversation presentation.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct ViewPreferences {
    /// Interface scale in percent, one of [`SCALES`].
    pub scale: u16,
    pub interface_text: u16,
    pub chat_text: u16,
    pub chat_width: u16,
    pub settings_width: u16,
    /// Radius of large surfaces, px at 100%.
    pub surface_radius: u16,
    /// Fold runs of tool calls into one row.
    pub compact_tools: bool,
    /// The left-hand navigation strip; hiding it does not clear bookmarks.
    #[serde(skip_serializing_if = "turn_markers_default")]
    pub turn_markers: bool,
    /// Follow a streaming answer to the end of the chat.
    pub autoscroll: bool,
    /// Show when the assistant turn completed.
    pub turn_time: bool,
    /// Show the model reported for the assistant turn.
    pub turn_model: bool,
    /// Show the reported average generation rate in tokens per second.
    pub turn_tps: bool,
    pub turn_input: bool,
    pub turn_output: bool,
    pub turn_cache: bool,
    pub turn_order: [TurnField; 6],
    /// Show enabled assistant turn metadata without hovering.
    pub turn_info_always: bool,
}

fn turn_markers_default(value: &bool) -> bool {
    *value
}

impl Default for ViewPreferences {
    fn default() -> Self {
        Self {
            scale: 100,
            interface_text: DEFAULT_INTERFACE_TEXT,
            chat_text: 16,
            chat_width: 820,
            settings_width: 720,
            surface_radius: 16,
            compact_tools: true,
            turn_markers: true,
            autoscroll: true,
            turn_time: true,
            turn_model: true,
            turn_tps: true,
            turn_input: false,
            turn_output: false,
            turn_cache: false,
            turn_order: TurnField::DEFAULT,
            turn_info_always: false,
        }
    }
}

impl ViewPreferences {
    pub fn scale_factor(&self) -> f32 {
        f32::from(self.scale) / 100.
    }

    /// Moves the scale `steps` positions along [`SCALES`]; 0 resets it.
    pub fn zoom(&mut self, steps: i32) {
        if steps == 0 {
            self.scale = Self::default().scale;
            return;
        }
        let at = SCALES
            .iter()
            .position(|scale| *scale >= self.scale)
            .unwrap_or(SCALES.len() - 1) as i32;
        let to = (at + steps).clamp(0, SCALES.len() as i32 - 1);
        self.scale = SCALES[to as usize];
    }

    pub(crate) fn validate(&self) -> Result<()> {
        if !TurnField::DEFAULT
            .iter()
            .all(|field| self.turn_order.contains(field))
        {
            return Err(anyhow!("duplicate fields in turn_order"));
        }
        if !SCALES.contains(&self.scale) {
            return Err(anyhow!("scale {} is not one of {SCALES:?}", self.scale));
        }
        for (field, value, range) in [
            ("interface_text", self.interface_text, INTERFACE_TEXT),
            ("chat_text", self.chat_text, CHAT_TEXT),
            ("chat_width", self.chat_width, CHAT_WIDTH),
            ("settings_width", self.settings_width, SETTINGS_WIDTH),
            ("surface_radius", self.surface_radius, SURFACE_RADIUS),
        ] {
            if !range.contains(&value) {
                return Err(anyhow!("{field} {value} is outside {range:?}"));
            }
        }
        Ok(())
    }
}

/// Panel of the session list; other panels are named by their extension.
pub const SESSIONS_PANEL: &str = "sessions";
/// Width of the side panel, px at 100%.
pub const SIDEBAR_WIDTH: RangeInclusive<f32> = 180.0..=640.0;

/// The side panel between the rail and the tabs.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct SidebarPreferences {
    /// Panel shown: [`SESSIONS_PANEL`] or an extension id; none while the
    /// side panel is closed.
    pub panel: Option<String>,
    pub width: f32,
}

impl Default for SidebarPreferences {
    fn default() -> Self {
        Self {
            panel: Some(SESSIONS_PANEL.to_owned()),
            width: 264.,
        }
    }
}

impl SidebarPreferences {
    pub(crate) fn validate(&self) -> Result<()> {
        if !SIDEBAR_WIDTH.contains(&self.width) {
            return Err(anyhow!("width {} is outside {SIDEBAR_WIDTH:?}", self.width));
        }
        Ok(())
    }
}

/// Which client extensions are on, and where their icons are.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct ExtensionPreferences {
    /// Extension order in the settings list and their pages.
    pub order: Vec<String>,
    pub disabled: Vec<String>,
    /// Icon places chosen by the user; others use the extension default.
    pub badges: BTreeMap<String, BadgePlace>,
    pub badge_order: Vec<String>,
    /// Icons fixed in place: they cannot be dragged.
    pub pinned: Vec<String>,
}
/// An independently selectable appearance and extension arrangement. Omitted
/// fields use built-in values, never model/session settings from the agent.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct VisualConfig {
    pub theme: ThemePreference,
    pub themes: ThemeNames,
    pub fonts: FontPreferences,
    pub motion: MotionPreference,
    pub hints: Hints,
    pub label_truncation: LabelTruncation,
    pub view: ViewPreferences,
    pub extensions: ExtensionPreferences,
    pub sidebar: SidebarPreferences,
    /// Package-owned presentation parameters, separate from agent settings.
    pub package_visual_settings: BTreeMap<String, Map<String, Value>>,
}
impl VisualConfig {
    pub fn validate(&self) -> Result<()> {
        self.fonts.validate()?;
        self.view.validate()?;
        self.hints.validate()?;
        self.sidebar.validate()?;
        for (kind, name) in [("dark", &self.themes.dark), ("light", &self.themes.light)] {
            if name.is_empty() || name.trim() != name || name.chars().any(char::is_control) {
                bail!("invalid {kind} theme name");
            }
        }
        for (package, values) in &self.package_visual_settings {
            if package.is_empty()
                || !package
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"-_".contains(&byte))
            {
                bail!("invalid visual settings package {package:?}");
            }
            validate_package_preferences(values)
                .with_context(|| format!("invalid visual settings for {package}"))?;
        }
        Ok(())
    }
}

/// Check the exact encoded size without allocating another JSON payload.
pub(crate) fn validate_package_preferences(values: &Map<String, Value>) -> Result<()> {
    serde_json::to_writer(PreferenceBytes(0), values)?;
    Ok(())
}

struct PreferenceBytes(usize);

impl std::io::Write for PreferenceBytes {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > 64 * 1024 - self.0 {
            return Err(std::io::Error::other(
                "visual preference map exceeds 64 KiB",
            ));
        }
        self.0 += bytes.len();
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

struct VisualWrite {
    path: PathBuf,
    value: VisualConfig,
    agent: Option<PathBuf>,
}
struct NewVisualWrite {
    path: PathBuf,
    value: Arc<VisualConfig>,
    agent: Option<PathBuf>,
}
