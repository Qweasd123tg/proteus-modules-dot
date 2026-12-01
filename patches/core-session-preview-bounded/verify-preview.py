"""Compile the exact old/new prefix functions and compare local synthetic input."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

RELATIVE = "crates/proteus-core/src/app_server/http/sessions.rs"
MAIN = r"""
fn main() {
    let chars = ['x', 'é', 'Ж', '界', '🦀', '\u{301}', ' ', '\n'];
    for n in 0..=320 {
        for shift in 0..chars.len() {
            let value: String = (0..n).map(|i| chars[(i + shift) % chars.len()]).collect();
            assert_eq!(before(&value), after(&value), "n={n}, shift={shift}");
        }
    }
    let huge = "🦀".repeat(1_000_000);
    assert_eq!(before(&huge), after(&huge));
    println!("2569 byte-identical previews");
}
"""

def function(checkout, name):
    source = (Path(checkout) / RELATIVE).read_text()
    definition, = re.findall(r"^fn truncate_session_preview\(text: &str\) -> String \{.*?^\}", source, re.M | re.S)
    return definition.replace("truncate_session_preview", name, 1)

old, new = sys.argv[1:]
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root / "probe.rs"
    binary = root / "probe"
    source.write_text("\n".join([function(old, "before"), function(new, "after"), MAIN]))
    subprocess.run(["rustc", "--edition=2024", str(source), "-o", str(binary)], check=True, timeout=20)
    subprocess.run([str(binary)], check=True, timeout=20)
