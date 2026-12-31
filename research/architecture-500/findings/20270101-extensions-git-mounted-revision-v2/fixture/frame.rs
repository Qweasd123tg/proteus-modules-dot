use serde::Serialize;
use crate::Value;
#[derive(Serialize)]
#[serde(tag = "type", rename = "fill")]
pub(super) struct Fill<T> {
    pub(super) children: T,
}

struct Comparator;
impl Comparator {
    fn same_render_key(old: &Value, new: &Value) -> bool {
        match (old, new) {
            (Value::Object(old), Value::Object(new)) => {
                old.len() == new.len()
                    && old
                        .iter()
                        .zip(new.iter())
                        .all(|((a, x), (b, y))| a == b && Self::same_render_key(x, y))
            }
            (Value::Array(old), Value::Array(new)) => {
                old.len() == new.len()
                    && old
                        .iter()
                        .zip(new)
                        .all(|(x, y)| Self::same_render_key(x, y))
            }
            (Value::Number(old), Value::Number(new)) => {
                if old.is_f64() && new.is_f64() {
                    old.as_f64().map(f64::to_bits) == new.as_f64().map(f64::to_bits)
                } else {
                    old == new
                }
            }
            // Avoid dispatching through generic Value equality again after
            // identifying the scalar variant in this ordered traversal.
            (Value::String(old), Value::String(new)) => old == new,
            (Value::Bool(old), Value::Bool(new)) => old == new,
            (Value::Null, Value::Null) => true,
            _ => false,
        }
    }

}
#[path="tabbed_tree.rs"]
mod tabbed_tree;
pub use tabbed_tree::SharedTabbedTree;
pub fn same(a:&SharedTabbedTree,b:&SharedTabbedTree)->bool { a.same_display(b,Comparator::same_render_key) }
