from pathlib import Path
import sys

for name, source in zip(("old", "new"), sys.argv[1:], strict=True):
    content = Path(source).read_text()
    fn = content[content.index("fn render_human_report("):]
    fn = fn.replace("fn render_human_report(", "pub fn render_human_report(", 1)
    prelude = "use super::*;\n" + ("use std::fmt::Write as _;\n" if name == "new" else "")
    Path(f"{name}.rs").write_text(prelude + fn)
