"""Run real Context Pack workers with inert retrieval callbacks and compare frames."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TEXT = "Ж🦀" * 32768
CASES = [
    ("simple", {}, [], False),
    ("simple", {"search_provider":"search", "max_search_results":0}, [], False),
    ("simple", {"memory_provider":"memory"}, ["memory"], False),
    ("simple", {"memory_provider":"memory", "search_provider":"search", "max_search_results":3},
     ["memory", "search"], False),
    ("simple", {"search_provider":"search", "max_search_results":3}, ["search"], True),
    ("repo_aware", {"providers":["memory","search"]}, [], False),
    ("codex_context", {"providers":["memory","search"]}, [], False),
]

def run(binary, root, module, config, providers, search_error):
    export = {"slot":"context","module_id":module}
    binding = {**export, "contract_version":"v3", "composition":"select_one",
               "module_config":config, "host_features":[]}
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
            assert read()["result"]["exports"][0]["module_id"] == module
            write({"id":"h:7:1", "method":"build",
                   "params":{"export":export,
                             "lineage":{"root_invocation_id":"h:7:1","parent_invocation_id":None,"depth":0},
                             "params":{"task":{"cwd":str(root),"text":TEXT},
                                       "attribution":{"execution_id":"00000000-0000-0000-0000-000000000001",
                                                      "agent":None}}}})
            for provider in providers:
                callback = read()
                assert callback["method"] == "host.context.provide"
                assert callback["params"]["invocation_id"] == "h:7:1"
                request = callback["params"]["params"]
                assert request["provider_id"] == provider and request["task"]["text"] == TEXT
                query = request["metadata"]
                assert query["text"] == TEXT
                if provider == "memory":
                    assert query["limit"] == 5
                else:
                    assert query["max_results"] == 3 and query["use_case"] == "simple_context"
                if search_error and provider == "search":
                    write({"id":callback["id"], "result":{"invalid":"not an array"}})
                else:
                    write({"id":callback["id"], "result":[]})
            reply = read()
            assert reply["id"] == "h:7:1" and "error" not in reply
            chunks = reply["result"]["result"]["chunks"]
            if module == "simple":
                assert chunks[0]["content"] == TEXT
            if search_error:
                assert chunks[-1]["source"] == "simple_context:search_error"
            if module == "codex_context":
                assert not chunks
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    return frames

before, after = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
with tempfile.TemporaryDirectory(prefix="proteus-retrieval-fixture-") as temp:
    total = 0
    for case in CASES:
        old, new = (run(binary, temp, *case) for binary in (before, after))
        assert old == new, case
        total += len(new)
        print(case, len(new), "identical frames")
    print(total, "identical frames total")
