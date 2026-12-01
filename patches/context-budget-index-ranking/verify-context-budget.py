"""Compare real Repo Aware workers across four byte-budget cases."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TEXT = "abc"
def chunk(source, content, score, provider=None):
    return {"source":source, "content":content, "path":None, "score":score,
            "metadata": {"provider":provider} if provider else None,
            "render_mode":"source_annotated"}

EVIDENCE = [chunk("early", "я", 0.5),
            chunk("rules", "xx", 0.0, "project_instructions"),
            chunk("too-large", "1234", 0.9), chunk("late-tie", "yy", 0.5)]
MANY = [chunk(f"entry-{i}", "я" * (1+i%7), (i%8)/8) for i in range(3072)]
CASES = {
    "all": (13, EVIDENCE, ["repo_aware:task", "early", "rules", "too-large", "late-tie"]),
    "admission": (7, EVIDENCE, ["repo_aware:task", "early", "rules"]),
    "rules-overflow": (1, EVIDENCE, None),
    "many": (128, MANY, []),
}
ATTR = {"execution_id":"00000000-0000-0000-0000-000000000001","agent":None}

def run(binary, root, case):
    limit, chunks, expected = CASES[case]
    export = {"slot":"context","module_id":"repo_aware"}
    binding = {**export, "contract_version":"v3", "composition":"select_one",
               "module_config":{"providers":["fixture_provider"],"max_context_bytes":limit},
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
            write({"id":"h:7:1", "method":"build",
                   "params":{"export":export,
                             "lineage":{"root_invocation_id":"h:7:1","parent_invocation_id":None,"depth":0},
                             "params":params}})
            callback = read()
            assert callback["method"] == "host.context.provide", callback
            request = callback["params"]["params"]
            assert request["provider_id"] == "fixture_provider" and request["task"]["text"] == TEXT
            write({"id":callback["id"], "result":chunks})
            result = read()
            assert result["id"] == "h:7:1", result
            if expected is None:
                assert "cannot fit loaded project instructions (2 bytes)" in result["error"]["message"], result
            else:
                chosen = result["result"]["result"]["chunks"]
                assert sum(len(c["content"].encode()) for c in chosen) <= limit
                if expected:
                    assert [c["source"] for c in chosen] == expected, chosen
                else:
                    indices = [int(c["source"].split("-")[1]) for c in chosen[1:]]
                    assert 0 < len(indices) < len(chunks) and indices == sorted(indices)
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    return frames

before, after = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
with tempfile.TemporaryDirectory(prefix="proteus-context-fixture-") as temp:
    for case in CASES:
        old = run(before, temp, case)
        new = run(after, temp, case)
        assert old == new, case
        print(case, len(new), "identical raw frames")
