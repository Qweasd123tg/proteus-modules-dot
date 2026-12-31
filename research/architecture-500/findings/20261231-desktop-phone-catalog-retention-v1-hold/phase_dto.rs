use serde::{Deserialize,Serialize};
/// A separate editor snapshot, never a fallback list of selectable routes.
/// Names here are display names. Edits carry no paths, credentials or config.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct PickerCatalog {
    pub revision: String,
    pub providers: Vec<PickerProvider>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct PickerProvider {
    pub name: String,
    pub models: Vec<PickerModel>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct PickerModel {
    pub id: String,
    pub visible: bool,
    pub efforts: Vec<PickerEffort>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct PickerEffort {
    pub name: String,
    pub visible: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct PickerEdit {
    pub revision: String,
    pub provider: usize,
    pub model: usize,
    pub change: PickerChange,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum PickerChange {
    Visible {
        visible: bool,
    },
    Effort {
        index: usize,
        visible: bool,
    },
    /// Final position in this provider, after removing the old entry.
    Move {
        to: usize,
    },
}

