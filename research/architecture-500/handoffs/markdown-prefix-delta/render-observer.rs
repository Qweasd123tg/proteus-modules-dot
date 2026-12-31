// Fixture-only observation; no product semantics change.
pub(super) fn fixture_child_owners(doc: &Document) -> Vec<Arc<Value>> { doc.children() }
