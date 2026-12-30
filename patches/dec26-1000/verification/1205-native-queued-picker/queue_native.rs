#[path = "all/support/mod.rs"]
mod support;
#[global_allocator]
static HEAP: support::heap::Counting = support::heap::Counting;
#[path = "queue_native/queue.rs"]
mod queue;

mod prompt {
    use crate::support::Harness;
    use serde_json::json;
pub(crate) fn restore_legacy_shell(h: &Harness, text: &str) {
    h.tui
        .prompt
        .stash
        .push(&h.tui, json!({ "text": text, "files": [], "agents": [], "skills": [], "pasted": [], "mode": "shell" }));
    h.tui.keymap.dispatch("prompt.stash.pop", None);
    h.wait_for("Shell");
    assert_eq!(h.textarea().text(), text);
}
}
