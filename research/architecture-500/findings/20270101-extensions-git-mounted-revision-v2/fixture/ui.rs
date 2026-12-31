use serde_json::{Value,json};
/// Adds optional fields to a node.
pub trait Node {
    fn with(self, key: &str, value: impl Into<Value>) -> Value;
    /// Adds the field only when `value` is `Some`.
    fn maybe(self, key: &str, value: Option<impl Into<Value>>) -> Value;
}

impl Node for Value {
    fn with(mut self, key: &str, value: impl Into<Value>) -> Value {
        if let Value::Object(map) = &mut self {
            map.insert(key.to_owned(), value.into());
        }
        self
    }

    fn maybe(self, key: &str, value: Option<impl Into<Value>>) -> Value {
        match value {
            Some(value) => self.with(key, value),
            None => self,
        }
    }
}

pub fn tree(id: &str, rows: Vec<Value>, action: &str) -> Value {
    json!({"type": "tree", "id": id})
        .with("rows", Value::Array(rows))
        .with("action", action)
}

/// A tree section header: a click sends `expand`/`collapse`; the keyboard
/// skips it while there are item rows, and can reopen it in a header-only tree. Options: `count`, `checked`.
pub fn tree_header(id: &str, label: &str, expanded: bool) -> Value {
    json!({"id": id, "label": label, "kind": "header", "expanded": expanded})
}

/// Value of a row checkbox: `true`, `false` or `"mixed"` when only some of
/// `total` are checked.
pub fn check_state(checked: usize, total: usize) -> Value {
    match checked {
        0 => json!(false),
        _ if checked >= total => json!(true),
        _ => json!("mixed"),
    }
}

/// Added and deleted line counts for a tree row's `stats`.
pub fn stats(added: u64, deleted: u64) -> Value {
    json!({"added": added, "deleted": deleted})
}

