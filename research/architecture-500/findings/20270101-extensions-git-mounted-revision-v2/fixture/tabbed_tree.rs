//! Keep a tab's heavy rows while replacing only the outer per-view controls.
use super::Fill;
use serde::ser::{SerializeMap, SerializeSeq};
use serde::{Serialize, Serializer};
use serde_json::{Map, Value};
use std::sync::Arc;

#[doc(hidden)]
pub struct SharedTabbedTree {
    pub label: &'static str,
    pub count: Option<usize>,
    /// Place the shared tab after the separately projected tab.
    pub second: bool,
    pub primary: Vec<Value>,
    pub secondary: Value,
    pub tree_index: usize,
    pub tree: Map<String, Value>,
    pub rows: Arc<Vec<Value>>,
    pub selected: Vec<usize>,
}

impl SharedTabbedTree {
    pub(super) fn same_display(&self, next: &Self, same: impl Fn(&Value, &Value) -> bool) -> bool {
        let same_values = |a: &[Value], b: &[Value]| {
            a.len() == b.len() && a.iter().zip(b).all(|(a, b)| same(a, b))
        };
        self.label == next.label
            && self.count == next.count
            && self.second == next.second
            && self.tree_index == next.tree_index
            && self.selected == next.selected
            && same_values(&self.primary, &next.primary)
            && same(&self.secondary, &next.secondary)
            && self.tree.len() == next.tree.len()
            && self
                .tree
                .iter()
                .zip(&next.tree)
                .all(|((a, x), (b, y))| a == b && same(x, y))
            && (Arc::ptr_eq(&self.rows, &next.rows) || same_values(&self.rows, &next.rows))
    }
}

#[derive(Serialize)]
#[serde(tag = "type", rename = "tabs")]
struct Tabs<'a> {
    action: &'static str,
    tabs: [Tab<'a>; 2],
}

#[derive(Serialize)]
#[serde(untagged)]
enum Tab<'a> {
    Shared {
        label: &'static str,
        #[serde(skip_serializing_if = "Option::is_none")]
        count: Option<usize>,
        children: Children<'a>,
    },
    Owned(&'a Value),
}

impl Serialize for SharedTabbedTree {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let shared = Tab::Shared {
            label: self.label,
            count: self.count,
            children: Children(self),
        };
        let other = Tab::Owned(&self.secondary);
        let tabs = if self.second {
            [other, shared]
        } else {
            [shared, other]
        };
        Fill {
            children: [Tabs {
                action: "tab",
                tabs,
            }],
        }
        .serialize(serializer)
    }
}

struct Children<'a>(&'a SharedTabbedTree);
impl Serialize for Children<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut output = serializer.serialize_seq(Some(self.0.primary.len()))?;
        for (i, child) in self.0.primary.iter().enumerate() {
            if i == self.0.tree_index {
                output.serialize_element(&Tree(self.0))?;
            } else {
                output.serialize_element(child)?;
            }
        }
        output.end()
    }
}

struct Tree<'a>(&'a SharedTabbedTree);
impl Serialize for Tree<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut output = serializer.serialize_map(Some(self.0.tree.len()))?;
        for (key, field) in &self.0.tree {
            if key == "rows" {
                output.serialize_entry(key, &Rows(self.0))?;
            } else {
                output.serialize_entry(key, field)?;
            }
        }
        output.end()
    }
}

struct Rows<'a>(&'a SharedTabbedTree);
impl Serialize for Rows<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut output = serializer.serialize_seq(Some(self.0.rows.len()))?;
        let mut selected = self.0.selected.iter().copied().peekable();
        for (i, row) in self.0.rows.iter().enumerate() {
            if selected.peek() == Some(&i) {
                selected.next();
                if let Some(fields) = row.as_object() {
                    output.serialize_element(&Selected(fields))?;
                    continue;
                }
            }
            output.serialize_element(row)?;
        }
        output.end()
    }
}

struct Selected<'a>(&'a Map<String, Value>);
impl Serialize for Selected<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut output = serializer.serialize_map(Some(self.0.len()))?;
        for (key, field) in self.0 {
            if key == "selected" {
                output.serialize_entry(key, &true)?;
            } else {
                output.serialize_entry(key, field)?;
            }
        }
        output.end()
    }
}
