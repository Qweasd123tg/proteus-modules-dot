"""Live Plan extension: exact stdout for real Current and Always plan widgets."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

fixture, package = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
spec = importlib.util.spec_from_file_location("plan_wire_fixture", fixture)
w = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(w)
raw = {}

class CaptureJson:
    def __getattr__(self, name):
        return getattr(json, name)

    def loads(self, text, *args, **kwargs):
        value = json.loads(text, *args, **kwargs)
        if isinstance(value, dict) and value.get("type") in ("view", "badge"):
            raw[id(value)] = text.rstrip("\n").encode("utf-8")
        return value

w.json = CaptureJson()

historical = [
    {"step":"Готово 🧪", "status":"completed"},
    {"step":"\r\n\t ", "status":"future-status"},
    {"step":"Подготовить", "status":"in_progress"},
    {"step":"Ожидать", "status":"pending"},
    {"step":"Wrong status type", "status":10},
    {"step":37, "status":"completed"},
]
expected = [
    ("Готово 🧪", "circle-check", "muted", False),
    ("Шаг без описания", "triangle-alert", "default", True),
    ("Подготовить", "circle-dot", "default", False),
    ("Ожидать", "minus", "default", False),
]
digest = hashlib.sha256()
frames = size = 0

def record(frame):
    global frames, size
    payload = raw[id(frame)] + b"\n"
    digest.update(payload)
    frames += 1
    size += len(payload)

def check_details(frame, expected_rows):
    assert frame["root"]["type"] == "stack", frame
    children = frame["root"]["children"]
    observed = []
    for row in children:
        icon, description, *notices = row["children"]
        assert icon["type"] == "icon", icon
        assert not notices or (len(notices)==1 and notices[0]["text"]=="Статус неизвестен"), row
        observed.append((description["text"], icon["name"], description["tone"], bool(notices)))
    assert observed == expected_rows, frame
    record(frame)

with tempfile.TemporaryDirectory(prefix="plan-owned-popup-") as tmp, w.api_server() as http:
    w.TEST_WIRE = Path(tmp)
    process = w.Process(package, f"http://127.0.0.1:{http.server_port}")
    session = "/session"
    def context(name, mode):
        process.send(dict(type="context", context=name, session_dir=session, workspace="/fixture",
                          window_visual=dict(revision=1, preferences=mode)))
    def mount(view, surface, window="fixture"):
        process.send(dict(type="render", context=window, view=view,
                          session_dir=session, surface=surface))
        output = "badge" if surface=="badge" else "view"
        return process.wait(lambda m:m.get("view")==view and m.get("type")==output)
    def close(*views):
        for view in views:
            process.send(dict(type="close", view=view))
    def setup(rows, *, reply_code=200, kind="done", encoded=False):
        compact = w.historical_tool_state()
        compact["tool"]["status"] = kind
        compact["tool"]["args"] = {"plan":rows}
        if encoded:
            compact["tool"]["args"] = {"plan":[{"step":"Shadowed","status":"done"}]}
            compact["tool"]["effective_args"] = json.dumps({"plan":rows},ensure_ascii=False)
        http.tool_state = compact
        http.tool_state_status=reply_code
    def requests(count):
        assert w.READS==[("/history/tool-state", session)]*count,w.READS
        assert w.TOOL_QUERIES==[("update_plan",session)]*count,w.TOOL_QUERIES
        assert not w.WRITES,w.WRITES
    try:
        context("fixture", {"visibility":"always"})
        context("other", {})
        setup(historical)
        process.send(dict(type="session_snapshot",context="fixture",session_dir=session,
                          state=w.state(),entries=[w.entry()]))
        # Badge can fill the authoritative cache before any popup builds a tree.
        badge = mount("global-badge", "badge")
        assert badge["title"]=="План 1/4" and badge["hidden"] is False,badge
        record(badge)
        check_details(mount("global-a","popup"), expected)
        check_details(mount("global-b","popup"), expected)
        current_expected=[("One","circle-check","muted",False),("Two","minus","default",False)]
        check_details(mount("current","popup","other"), current_expected)
        requests(1)
        close("global-a")
        check_details(mount("global-a","popup"), expected)
        requests(1)
        close("global-a","global-b","global-badge")
        setup(historical, encoded=True)
        check_details(mount("global-a","popup"), expected)
        requests(2)
        close("global-a")
        setup([])
        empty=mount("global-a","popup")
        assert empty["root"]["children"]==[],empty
        record(empty)
        requests(3)
        close("global-a")

        for code, status, count, message in [
            (409, "done", 4, "История чата ещё не готова"),
            (200, "running", 5, "Сохранённое обновление плана не подтверждено."),
        ]:
            setup(historical,reply_code=code,kind=status)
            unavailable=mount("global-a","popup")
            nodes=list(w.walk(unavailable["root"]))
            assert any(message in node.get("text","") for node in nodes),unavailable
            assert any(node.get("action")=="retry_plan" for node in nodes),unavailable
            record(unavailable)
            requests(count)
            close("global-a")

        setup(historical)
        check_details(mount("global-a","popup"),expected)
        requests(6)
        close("global-a","current")
    finally:
        process.close()
    assert not any(frame.get("type") in ("open_document","set_session","content_error")
                   for frame in process.wire)
    queries=json.dumps(w.TOOL_QUERIES,separators=(",",":")).encode()
    print(json.dumps(dict(frames=frames, bytes=size, frame_sha256=digest.hexdigest(),
                          gets=len(w.READS), query_sha256=hashlib.sha256(queries).hexdigest()),
                     sort_keys=True))
