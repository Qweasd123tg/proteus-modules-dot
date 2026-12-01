"""Compare Markdown worker output for renderer policy updates in one view."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

POLICIES = [
    ["tex", 9, "latex", "mermaid", "mermaid"],
    ["tex", None, "latex", "mermaid", "mermaid"],
    ["mermaid", "tex", "latex"],
    ["tex", {"ignored": True}],
    {},
    ["latex", "md", "mermaid"],
]
SOURCE = "Inline $E=mc^2$.\n\n```mermaid\ngraph TD\n\n```\n\n```md\n# example\n```\n"

def worker(root):
    manifest = json.loads((root / "extension.json").read_text())
    frames = [{"type": "hello", "protocol": manifest["protocol"],
               "features": manifest["required_features"], "workspace": "",
               "server": {"origin": "", "token": ""}}]
    for n, languages in enumerate(POLICIES, 1):
        frames.append({"type": "render", "surface": "content", "view": "fixture",
                       "context": "fixture", "session_dir": "/fixture",
                       "content": {"language": "markdown", "source": SOURCE, "revision": n,
                                   "context": {"languages": languages}}})
    with tempfile.TemporaryDirectory() as config:
        result = subprocess.run(manifest["command"], cwd=root,
                                env={**os.environ, "XDG_CONFIG_HOME": config},
                                input=b"".join((json.dumps(x) + "\n").encode() for x in frames),
                                capture_output=True, check=True, timeout=10)
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    views = [row for row in rows if row.get("view") == "fixture" and row["type"] == "view"]
    assert len(views) == len(POLICIES), rows
    def embedded(node):
        inside = [node["language"]] if node.get("type") == "content" else []
        inside += [child["language"] for child in node.get("inlines", [])]
        for child in node.get("children", []):
            inside.extend(embedded(child))
        return inside
    names = [set(embedded(view["root"])) for view in views]
    assert names == [{"mermaid", "latex"}] * 3 + [{"tex"}, set(), {"mermaid", "latex"}], names
    return result.stdout

old, new = (worker(Path(p).resolve(strict=True)) for p in sys.argv[1:])
assert old == new
print(f"{len(new.splitlines())} byte-identical frames including mixed and changed language policies")
