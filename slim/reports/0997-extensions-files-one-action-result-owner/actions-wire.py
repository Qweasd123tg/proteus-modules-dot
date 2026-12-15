"""Files command errors and local actions. Args: built package dir, stock tests/wire.py."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

package, fixture = [Path(arg).resolve() for arg in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("files_stock_fixture", fixture)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
observed = []
blocked = []

class Api(w.Api):
    def do_POST(self):
        blocked.append(self.path)
        self.send_error(403)

w.Api = Api
with tempfile.TemporaryDirectory(prefix="files-local-") as tmp, w.api_server() as server:
    w.TEST_WIRE = Path(tmp)
    manifest = json.loads((package / "extension.json").read_text())
    # Isolate the compatibility branch without changing the package on disk.
    manifest["required_features"].remove("documents.retarget.v1")
    proc = w.Process(package, f"http://127.0.0.1:{server.server_port}", manifest=manifest)
    try:
        assert "documents.retarget.v1" not in proc.features
        proc.render("panel", lambda f:any(n.get("id") == "files" for n in w.walk(f["root"])))
        create, rename, unsupported = ("Введите имя внутри папки.", "Введите новое имя.",
                                        "Клиент не поддерживает переименование открытых документов")
        def event(name):
            return {"value": "sample.py", "text": name}
        cases = [
            ("new-file", event(""), create),
            ("new-folder", event("   /   ".strip()), create),
            ("new-folder", event("../oops"), create),
            ("rename", event("."), rename),
            ("rename", event("sample.py"), rename),
            ("rename", event("отчёт.rs"), unsupported),
            ("delete", "", unsupported),
            ("unknown", {}, unsupported),
            ("copy", "док.txt", unsupported),
            ("collapse-all", "", unsupported),
            ("expand-all", "", unsupported),
            ("diff", "sample.py", unsupported),
        ]
        for seq, (action, value, expected) in enumerate(cases, 1):
            proc.action("panel", action, value, sequence=seq)
            frame = proc.wait(lambda f: f.get("type") == "view" and f.get("view") == "panel"
                              and f.get("sequence") == seq)
            errors = [n["text"] for n in w.walk(frame["root"]) if n.get("tone") == "danger"
                      and n.get("type") == "text"]
            assert errors == [expected], (seq, errors)
            observed.append((seq, action, errors))
    finally:
        proc.close()
    extra = [f for f in proc.wire if f["type"] in ("open_document", "clipboard", "retarget_document")]
    assert [f["type"] for f in extra] == ["clipboard", "open_document"], extra
    assert extra[0]["text"] == "док.txt" and extra[1]["argument"] == "sample.py" and not extra[1]["preview"]
    assert not blocked, blocked
    data = json.dumps([observed, extra], ensure_ascii=False, separators=(",", ":")).encode()
    print(len(observed), len(extra), len(data), hashlib.sha256(data).hexdigest())
