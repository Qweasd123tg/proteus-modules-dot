"""Compare real Context Pack request order with inert provider responses."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

CASES = {
    "this __BuildCache__ buildcache BUILDCACHE route Route API api response Later": [
        "BuildCache", "route", "API", "response"
    ],
    "разбор текста": ["разбор текста"],
    " \t ": [],
}

def run(binary, workspace, module, text, expected):
    target = {"slot": "context", "module_id": module}
    config = {"providers": ["search"], "search_provider": "fixture-search", "max_search_results": 8}
    with subprocess.Popen([binary], cwd=workspace, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        frames = []

        def send(frame):
            child.stdin.write(json.dumps({"jsonrpc":"2.0", **frame}) + "\n")
            child.stdin.flush()

        def read():
            line = child.stdout.readline()
            assert line, child.stderr.read()
            frames.append(line)
            return json.loads(line)

        send({"id":"h:1:0", "method":"initialize", "params":{
            "protocol_version":"v3", "component_id":"query-parity",
            "exports":[{**target, "contract_version":"v3", "composition":"select_one",
                        "module_config":config, "host_features":[]}]}})
        assert read()["result"]["exports"][0]["module_id"] == module
        ident = "h:1:1"
        send({"id":ident,"method":"build","params":{
            "export":target,"lineage":{"root_invocation_id":ident,"parent_invocation_id":None,"depth":0},
            "params":{"task":{"text":text,"cwd":str(workspace)},
                      "attribution":{"execution_id":"00000000-0000-0000-0000-000000000001","agent":None}}}})
        for term in expected:
            callback = read()
            assert callback["method"] == "host.context.provide", callback
            body = callback["params"]["params"]
            assert body["provider_id"] == "fixture-search" and body["metadata"]["text"] == term, body
            assert body["metadata"]["max_results"] == (8 + len(expected) - 1) // len(expected), body
            send({"id":callback["id"],"result":[
                {"source":"fixture","content":term,"render_mode":"source_annotated","metadata":{}}]})
        response = read()
        assert response["id"] == ident and "result" in response, response
        child.stdin.close()
        assert child.wait(timeout=5) == 0, child.stderr.read()
        return frames

if __name__ == "__main__":
    stock, candidate = (Path(p).resolve() for p in sys.argv[1:])
    total = 0
    with tempfile.TemporaryDirectory(prefix="proteus-query-parity-") as directory:
        for module in ("repo_aware", "codex_context"):
            for text, expected in CASES.items():
                before, after = (run(bin, Path(directory), module, text, expected)
                                 for bin in (stock, candidate))
                assert before == after
                total += len(before)
    print(f"{total} identical ordered worker frames")
