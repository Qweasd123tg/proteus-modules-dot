from pathlib import Path
import sys

root = Path(sys.argv[1]) / "src"
types = (root / "agents/codex/types.rs").read_text()
model = types.split("pub struct Model {", 1)[1].split(
    "#[derive(Clone, Debug, PartialEq)]", 1)[0]
model = "#[derive(Clone, Debug, PartialEq)]\npub struct Model {" + model
conv = (root / "conversations.rs").read_text()
conv = conv.split("/// Explicit native Codex choices", 1)[1].split("#[cfg(test)]", 1)[0]
conv = "// Explicit native Codex choices" + conv
conv = "\n".join(line for line in conv.splitlines() if not line.startswith("#[serde"))
conv = conv.replace(", Serialize, Deserialize", "")
menu = (root / "ui/chat/codex/controls.rs").read_text().split("let model_menu", 1)[1].split(
    "let effort_menu", 1)[0]
action = menu.split("let chat = chat.clone();", 1)[1].split("menu.item(", 1)[0].strip()
label = menu.split("crate::ui::selection::menu_option(", 1)[1].split(")\n", 1)[0].strip()
effect = menu.split("chat.update(cx, |this, cx| {", 1)[1].split("})", 1)[0].strip()
print("mod agents { pub mod codex {", model, "} }")
print("use agents::codex::Model;")
print(conv)
print('''
#[derive(Default)]
struct Binding {
    model: Option<String>,
    effort: Option<String>,
}
struct Session(bool);
impl Session { fn running(&self) -> bool { self.0 } }
struct Chat { session: Session, codex: Option<Binding> }
#[derive(Default)]
struct Context { saves: usize, notifications: usize }
impl Chat {
    fn remember_codex_selection(&self, cx: &mut Context) { cx.saves += 1; }
}
impl Context {
    fn notify(&mut self) { self.notifications += 1; }
}
fn row(
    model: &Model,
    selected: &Option<String>,
) -> ((String, bool), impl Fn(&mut Chat, &mut Context) + use<>) {
''')
print(action)
print("let presentation = (" + label + ");")
print("let action = move |this: &mut Chat, cx: &mut Context| {")
print(effect)
print("}; (presentation, action) }")
print(Path(__file__).with_name("codex-model-menu-witness-tests.rs").read_text())
