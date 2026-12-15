"""Check sensitivity to mis-projected labels, controls and already pending values."""
from pathlib import Path
import os
import subprocess
import sys

from wire import execute, generated

tree, work = map(Path, sys.argv[1:])
target = Path(os.environ["CARGO_TARGET_DIR"]) / "debug"
sdk = os.environ.get("SDK")
if not sdk:
    sdk = next(target.rglob("libproteus_extension-63d44ae69046104a.rlib"))
links = sorted({
    str(item.parent)
    for suffix in ("*.rlib","*.rmeta","*.so") for item in target.rglob(suffix)
})
cases = list(generated())
main = (tree / "packages/mode/src/main.rs").read_text()
work.mkdir(parents=True, exist_ok=True)
rust = work / "main.rs"
exe = work / "mode"
args = ["rustc", "--edition=2024", "-Awarnings", "-o", str(exe),
        "--extern", f"proteus_extension={sdk}", str(rust),
        *[arg for path in links for arg in ("-L",f"dependency={path}")]]


def compile(source):
    rust.write_text(source)
    subprocess.run(args, check=True)


mutants = [
 ("lose-pending-null", ".pending_setting(id)", ".pending_setting(id).filter(|value| !value.is_null())"),
 ("treat-saved-null-as-confirmed", '.get("value").filter(|value| !value.is_null())', '.get("value")'),
 ("take-last-option", ".enumerate()\n        .find(|(_, row)|", ".enumerate().rev()\n        .find(|(_, row)|"),
 ("take-last-control", "host.setting(id)", '''host.iter_session_settings()
            .filter(|setting| setting.str("id") == id)
            .last().map(|setting| setting.at("control"))'''),
 ("hide-named-mode", 'id != "_default"', 'id == "_default"'),
 ("ignore-demo-catalog", "*slot = index;", "let _ = (slot, index);"),
 ("omit-first-unnamed-label", 'None => raw_label(option.at("value")),', 'None => Cow::Borrowed("—"),'),
]
compile(main)
reference = execute(exe, cases)
for name, before, after in mutants:
    assert main.split("#[cfg(test)]")[0].count(before) == 1, name
    compile(main.replace(before, after, 1))
    try:
        observed = execute(exe, cases)
    except AssertionError:
        print(name, "caught by independent expectation", flush=True)
    else:
        assert observed[-1] != reference[-1], name
        print(name, "caught by raw transcript", observed[-1][:16], flush=True)
