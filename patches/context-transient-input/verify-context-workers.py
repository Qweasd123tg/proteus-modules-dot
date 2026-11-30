"""Compare native Context Pack frames with one local synthetic callback."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TEXT = "Ж🦀" * 32768
ATTR = {"execution_id":"00000000-0000-0000-0000-000000000001","agent":None}

def run(binary, root, case):
    export = {"slot":"context","module_id":"repo_aware"}
    binding = {**export, "contract_version":"v3", "composition":"select_one",
               "module_config":{"providers":["fixture_provider"],"max_context_bytes":300000},
               "host_features":[]}
    frames = []
    with subprocess.Popen([binary], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def write(message):
            child.stdin.write((json.dumps({"jsonrpc":"2.0", **message}, ensure_ascii=False)+"\n").encode())
            child.stdin.flush()

        def read():
            line = child.stdout.readline()
            assert line, "worker closed stdout"
            frames.append(line)
            return json.loads(line)

        try:
            write({"id":"h:7:0","method":"initialize",
                   "params":{"protocol_version":"v3","component_id":"fixture","exports":[binding]}})
            assert read()["result"]["exports"][0]["module_id"] == "repo_aware"
            task = {"cwd":str(root), "text":TEXT}
            params = {"task":task, "attribution":ATTR}
            if case == "malformed_request":
                params["task"] = {"cwd": str(root), "text": False}
            write({"id":"h:7:1", "method":"build",
                   "params":{"export":export,
                             "lineage":{"root_invocation_id":"h:7:1","parent_invocation_id":None,"depth":0},
                             "params":params}})
            if case != "malformed_request":
                callback = read()
                assert callback["method"] == "host.context.provide", callback
                assert callback["params"]["invocation_id"] == "h:7:1", callback
                request = callback["params"]["params"]
                assert request["provider_id"] == "fixture_provider" and request["task"]["text"] == TEXT
                if case == "success":
                    write({"id":callback["id"], "result":[{"source":"fixture","content":"local fixture chunk",
                                        "path":None,"score":None,"metadata":None,
                                        "render_mode":"source_annotated"}]})
                else:
                    write({"id":callback["id"], "result":{"not":"a chunk array"}})
            result = read()
            assert result["id"] == "h:7:1", result
            if case == "success":
                chunks = result["result"]["result"]["chunks"]
                assert [c["content"] for c in chunks] == [TEXT, "local fixture chunk"]
            else:
                assert result["error"]["message"], result
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    return frames

before, after = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
with tempfile.TemporaryDirectory(prefix="proteus-context-fixture-") as temp:
    for case in ("success", "malformed_reply", "malformed_request"):
        old = run(before, temp, case)
        new = run(after, temp, case)
        assert old == new, case
        print(case, len(new), "identical raw frames")
