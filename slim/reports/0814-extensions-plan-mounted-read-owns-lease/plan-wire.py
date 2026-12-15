"""Drive Plan's real worker through ordinary view rebinds and shared read leases."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

fixture_path, package = map(lambda value:Path(value).resolve(), sys.argv[1:])
spec = importlib.util.spec_from_file_location("stock_plan_wire", fixture_path)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)


def names(response):
    return [node["text"] for node in wire.walk(response["root"]) if node.get("type")=="text"]


with tempfile.TemporaryDirectory(prefix="plan-bound-") as tmp, wire.api_server() as server:
    wire.TEST_WIRE=Path(tmp)
    origin=f"http://127.0.0.1:{server.server_port}"
    worker=wire.Process(package,origin)
    session="/session"
    def bind(view,surface,context="fixture"):
        expected="badge" if surface=="badge" else "view"
        worker.send({"type":"render","view":view,"context":context,"surface":surface,"session_dir":session})
        return worker.wait(lambda message:message.get("view")==view and message.get("type")==expected)
    def check_count(n):
        assert wire.READS == [("/history/tool-state",session)]*n,wire.READS
        assert wire.TOOL_QUERIES == [("update_plan",session)]*n,wire.TOOL_QUERIES
        assert not wire.WRITES,wire.WRITES
    def saved(name,status=200):
        server.tool_state=wire.historical_tool_state()
        server.tool_state["tool"]["args"]["plan"][0]["step"]=name
        server.tool_state_status=status
    try:
        for id,attributes in [
            ("fixture",{"visibility":"always"}),
            ("current-window",{})]:
            worker.send({"type":"context","context":id,"session_dir":session,
                         "window_visual":{"revision":1,"preferences":attributes}})
        worker.send({"type":"session_snapshot","session_dir":session,"state":wire.state(),"entries":[wire.entry()]})
        saved("shared")
        assert names(bind("read-a","popup"))==["shared"]
        assert bind("read-b","badge")["title"]=="План 1/1"
        assert bind("other","badge","current-window")["title"]=="План 1/2"
        check_count(1)
        # Same view, diagnostic Page: release this consumer but keep read-b.
        bind("read-a","page")
        saved("after-rebind")
        assert names(bind("read-c","popup"))==["shared"]
        check_count(1)
        worker.send({"type":"close","view":"read-b"})
        worker.send({"type":"close","view":"read-c"})
        # Page and Current remain mounted, but are not leases.
        assert names(bind("read-a","popup"))==["after-rebind"]
        check_count(2)
        # An unavailable attempt is also shared; only a mounted popup retry
        # can discard this failure. Rebinding it to Current makes no GET.
        worker.send({"type":"close","view":"read-a"})
        saved("ignored-409",409)
        assert any(node.get("action")=="retry_plan" for node in wire.walk(bind("read-a","popup")["root"]))
        assert bind("read-b","badge")["title"]=="План недоступен"
        check_count(3)
        saved("recovered")
        worker.action("read-b","retry_plan",None,sequence=17)
        bind("barrier","page")
        assert bind("read-b","badge")["title"]=="План недоступен"
        check_count(3)
        worker.action("read-a","retry_plan",None,sequence=18)
        recovered=worker.wait(lambda m: m["type"]=="view" and m.get("view")=="read-a" and m.get("sequence")==18)
        assert names(recovered)==["recovered"],recovered
        check_count(4)
    finally:
        worker.close()
    assert not any(message["type"] in ("set_session","open_document","content_error") for message in worker.wire)
    canonical=json.dumps([worker.wire,wire.READS,wire.TOOL_QUERIES],
                         separators=(",",":"),ensure_ascii=False).encode()
    print(json.dumps({"frames":len(worker.wire),"gets":len(wire.READS),"bytes":len(canonical),
                      "sha256":hashlib.sha256(canonical).hexdigest()},sort_keys=True))
