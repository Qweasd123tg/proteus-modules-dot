"""Compare raw bytes from two packaged Plan previews with no session or server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

def preview(package):
    manifest = json.loads((package / "extension.json").read_text())
    inputs = [
        {"type":"hello", "protocol":manifest["protocol"], "features":manifest["required_features"],
         "workspace":"", "server":{"origin":"", "token":""}},
        {"type":"context", "context":"fixture", "workspace":"", "session_dir":None,
         "window_visual":{"revision":0, "preferences":{}}},
        {"type":"render", "context":"fixture", "surface":"preview", "view":"preview", "session_dir":None,
         "content":{"language":"", "source":"", "context":{}}},
        {"type":"close", "view":"preview"},
    ]
    with tempfile.TemporaryDirectory() as home:
        result = subprocess.run(manifest["command"], cwd=package, env={**os.environ, "XDG_CONFIG_HOME":home},
                                input=b"".join((json.dumps(x)+"\n").encode() for x in inputs),
                                capture_output=True, timeout=10, check=True)
    assert not result.stderr, result.stderr
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    view, = [row for row in replies if row.get("view")=="preview" and row["type"]=="view"]
    assert view.get("session_dir") is None
    assert not any(row["type"] in ("open_document", "set_session", "command") for row in replies)
    expected = [("circle-check", "Изучить задачу"), ("circle-dot", "Подготовить изменения"),
                ("minus", "Проверить результат")]
    assert [(row["children"][0]["name"], row["children"][1]["text"])
            for row in view["root"]["children"]] == expected
    return result.stdout

old, new = (preview(Path(arg).resolve(strict=True)) for arg in sys.argv[1:])
assert old == new
print(f"{len(new.splitlines())} byte-identical raw preview frames")
