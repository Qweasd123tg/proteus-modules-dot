"""Run once inside each throwaway copy. Never edit the installed SDK."""
import shutil
from pathlib import Path
me = Path(__file__).resolve().parent
root = Path.cwd()
p = root / "sdk/src/host.rs"
text = p.read_text()
needle = "routes: HashMap<String, ViewRoute>,"
if needle not in text: needle = needle.replace("String","Arc<str>")
assert text.count(needle) == 1 and "mod route_probe;" not in text
p.write_text(text.replace(needle,needle.replace("ViewRoute>", "ViewRoute, route_probe::Seed>")) + "\n#[cfg(test)]\nmod route_probe;\n")
shutil.copy(me / "route_probe.rs", root / "sdk/src/host")
probe=root/"sdk/src/host/route_probe.rs"
if "fn poll_views(&self) -> impl Iterator<Item = (&Arc<str>, &Option<String>)>" in text:
    assert probe.read_text().count(".poll_views()") == 2
    probe.write_text(probe.read_text().replace(".poll_views()", ".poll_views().map(|(id, _)| id)"))
if "view_order: BTreeSet<Arc<str>>" in text:
    invariant = """assert_eq!(self.view_order.len(), self.routes.len());
        for id in &self.view_order {
            assert!(Arc::ptr_eq(id, self.routes.get_key_value(id).unwrap().0));
        }"""
elif "views: BTreeMap<" in text:
    invariant = """assert_eq!(self.views.len(),self.routes.len());
        for id in self.views.keys() { assert!(self.routes.contains_key(id)); }"""
else:
    raise RuntimeError("unsupported SDK shape")
with probe.open("a") as f:
    f.write("\nimpl Host { fn check_ownership(&self) {" + invariant + "} }\n")
