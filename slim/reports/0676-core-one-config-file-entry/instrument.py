"""Insert test-only, current-thread event taps into a fresh temporary Core checkout."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "crates/proteus-core/src/core/config"
inputs = root / "inputs.rs"
loading = root / "loading.rs"
i, l = inputs.read_text(), loading.read_text()
assert "arch147" not in i + l
for where, kind in [
    ("    pub(crate) fn observe(&mut self, path: &Path) {", "observe"),
    ("    fn read(path: &Path) -> Self {", "stamp"),
]:
    assert i.count(where) == 1
    i = i.replace(where, where + f'\n        #[cfg(test)]\n        arch147::mark("{kind}", path);')
for label, path, anchor in [
    ("metadata-root", "&physical", "        let metadata = tokio::fs::metadata(&physical)"),
    ("canonical", "path", "    let canonical = std::fs::canonicalize(path)"),
    ("metadata", "&canonical", "    let metadata = std::fs::metadata(&canonical)"),
    ("directory", "path", "    let entries = std::fs::read_dir(path)"),
    ("file", "path", "    let content = std::fs::read_to_string(path)"),
    ("instruction", "&path", "                    let text = tokio::fs::read_to_string(&path)"),
]:
    assert l.count(anchor) == 1
    indent = " " * (len(anchor) - len(anchor.lstrip()))
    l = l.replace(anchor, f'{indent}#[cfg(test)]\n{indent}super::inputs::arch147::mark("{label}", {path});\n' + anchor)
inputs.write_text(i + "\n" + Path(__file__).with_name("probe.rs").read_text())
loading.write_text(l)
