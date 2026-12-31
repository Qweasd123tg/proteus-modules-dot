use crate::model::Staging;
use proteus_extension::{Value,json};
use proteus_extension::ui::Node;
/// Menus and diff buttons act on the whole file, not on a staging section.
pub(super) fn stage_action(
    node: impl FnOnce(&str, &str) -> Value,
    path: &str,
    staging: Staging,
) -> Value {
    let (label, action, icon) = match staging {
        Staging::Staged => ("Unstage", "unstage", "minus"),
        _ => ("Stage", "stage", "plus"),
    };
    node(label, action)
        .with("value", json!([path]))
        .with("icon", icon)
}

/// Display only. Operations use the original file status, not its presentation.
pub(super) struct FileStatus<'a> {
    pub label: &'a str,
    pub icon: &'static str,
    pub tone: &'static str,
    pub strike: bool,
}

pub(super) fn file_status(status: &str) -> FileStatus<'_> {
    let (label, icon, tone, strike) = match status {
        "conflict" => ("конфликт", "triangle-alert", "warning", false),
        "deleted" => ("удалён", "square-minus", "danger", true),
        "added" => ("добавлен", "square-plus", "success", false),
        "untracked" => ("новый", "square-plus", "success", false),
        "renamed" => ("переименован", "square-dot", "warning", false),
        "modified" => ("изменён", "square-dot", "warning", false),
        other => (other, "square-dot", "warning", false),
    };
    FileStatus {
        label,
        icon,
        tone,
        strike,
    }
}

