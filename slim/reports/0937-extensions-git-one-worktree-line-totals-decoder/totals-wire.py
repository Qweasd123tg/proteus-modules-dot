#!/usr/bin/env python3
"""Check both Git aggregate count consumers on real read-only worker wire."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import urllib.parse

package, fixture = [Path(value).resolve() for value in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("git_status_wire", fixture)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
MISSING = object()
PATH = "папка/мелочь 🧪.txt"
PATCH = "+строка 1\n−строка 2\n"
REQUESTS = []
FRAMES = {}
MAX = 2**63 - 1
MIN = -2**63


class Raw:
    def __getattr__(self, attr):
        return getattr(json, attr)

    def loads(self, data):
        frame = json.loads(data)
        if isinstance(frame, dict) and frame.get("type") == "view":
            FRAMES[id(frame)] = data.rstrip("\n").encode()
        return frame


wire.json = Raw()


class Api(wire.Api):
    def do_GET(self):
        assert self.headers["Authorization"] == "Bearer fixture"
        parsed = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        assert query.get("session_dir") == ["/session"], query
        REQUESTS.append((parsed.path, parsed.query))
        if parsed.path == "/workspace/changes":
            assert set(query) == {"session_dir"}, query
            result = SNAPSHOT
        elif parsed.path == "/workspace/branches":
            assert set(query) == {"session_dir"}, query
            result = {"current": "main", "branches": [{"name": "main"}], "truncated": False}
        elif parsed.path == "/workspace/diff":
            assert query.get("path") == [PATH], query
            assert set(query) == {"session_dir", "path"}, query
            result = {"path": PATH, "kind": "text", "patch": PATCH, "revision": "fixture-rev"}
        else:
            raise AssertionError((parsed.path, query))
        body = json.dumps(result, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        raise AssertionError(f"Unexpected write {self.path}")


wire.Api = Api
DIGEST = hashlib.sha256()
TOTAL = 0


def included(message, view, title=None):
    return (message.get("type") == "view" and message.get("session_dir") == "/session"
            and message.get("view") == view and (title is None or message.get("title") == title))


def record(frame):
    global TOTAL
    raw = FRAMES[id(frame)] + b"\n"
    TOTAL += len(raw)
    DIGEST.update(raw)


CASES = [
    (MISSING, MISSING, 0, 0), (8, MISSING, 8, 0), (MISSING, 7, 0, 7),
    (None, None, 0, 0), ("12", "8", 0, 0), (True, {"counter": 9}, 0, 0),
    ([], False, 0, 0), (-1, -4, -1, -4), (-7, 2, -7, 2),
    (14, -6, 14, -6), (12.9, -3.8, 12, -3), (-0.9, 0.95, 0, 0),
    (MAX, MIN, MAX, MIN), (2**64 - 1, -1e50, MAX, MIN),
    (1e40, 5.9, MAX, 5), (1_250_000, 3200, 1_250_000, 3200),
    (1000, 999, 1000, 999), (0, 0, 0, 0),
]

with tempfile.TemporaryDirectory(prefix="git-totals-") as temp, wire.api_server() as server:
    wire.TEST_WIRE = Path(temp)
    for index, (added, deleted, expected_add, expected_del) in enumerate(CASES):
        for truncated in (False, True):
            entries = [] if index % 3 == 0 else [{
                "path": PATH, "status": "modified", "unstaged": "modified",
                "revision": "fixture-rev", "added": 274, "deleted": 159,
            }]
            SNAPSHOT = {"repository": True, "branch": "main", "entries": entries,
                        "truncated": truncated, "upstream": "origin/main"}
            if added is not MISSING:
                SNAPSHOT["added"] = added
            if deleted is not MISSING:
                SNAPSHOT["deleted"] = deleted
            start = len(REQUESTS)
            process = wire.Process(package, f"http://127.0.0.1:{server.server_port}")
            exact = f"+{expected_add} −{expected_del}"
            try:
                process.send({"type": "render", "surface": "panel", "view": "panel",
                              "session_dir": "/session"})
                panel = process.wait(lambda m: included(m, "panel") and any(
                    node.get("hint") == "Переключить ветку" for node in wire.walk(m["root"])))
                changes = next(tab for node in wire.walk(panel["root"])
                               for tab in node.get("tabs", []) if tab["label"] == "Changes")
                controls = tuple(wire.walk(changes["children"][0]))
                diff = next(node for node in controls if node.get("action") == "diff_all")
                visible = expected_add > 0 or expected_del > 0
                hint = f"Все изменения · {exact}" if visible else "Все изменения"
                assert diff["hint"] == hint and diff["disabled"] == (not entries), (index, diff)
                assert sum(str(n.get("text","")).startswith("+") and " −" in str(n.get("text",""))
                           for n in controls) == int(visible), (index, controls)
                record(panel)
                process.send({"type": "render", "surface": "document", "view": "changes",
                              "argument": "Все изменения", "session_dir": "/session"})
                def complete(m):
                    if not included(m, "changes", "Working Tree"):
                        return False
                    nodes = tuple(wire.walk(m["root"]))
                    if entries:
                        return any(n.get("type")=="diff" and n.get("patch")==PATCH for n in nodes)
                    return any("Изменения: 0" == n.get("text") or
                               "Загружено изменений: 0" == n.get("text") for n in nodes)
                doc = process.wait(complete)
                body = doc["root"]["children"]
                totals = f"По загруженным: {exact}" if truncated else exact
                assert body[0]["children"][1]["text"] == totals, (index, truncated, body[0])
                assert any(node.get("text") == "Список изменений неполный." for node in body) == truncated
                if entries:
                    view = next(node for node in body if node["type"]=="diff")
                    assert [file["path"] for file in view["files"]] == [PATH]
                record(doc)
            finally:
                process.close()
            paths = Counter(path for path, _ in REQUESTS[start:])
            needed = Counter({"/workspace/changes": 1, "/workspace/branches": 1})
            if entries:
                needed["/workspace/diff"] = 1
            assert paths == needed, (index, truncated, paths, needed)

print(len(CASES)*2, len(CASES)*4, TOTAL, DIGEST.hexdigest(), len(REQUESTS),
      sorted(Counter(path for path, _ in REQUESTS).items()))
