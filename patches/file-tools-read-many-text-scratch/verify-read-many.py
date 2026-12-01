"""Compare actual read_many_files worker frames using only a local fixture."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

PATHS = ["тест.txt", "alpha.txt"]
CASES = [
    ({"paths":PATHS, "line_numbers":True}, True),
    ({"paths":PATHS, "max_bytes_total":34}, True),
    ({"paths":PATHS * 10}, True),
    ({"paths":[*PATHS, 1]}, False),
    ({"paths":["alpha.txt"] * 21}, False),
    ({"paths":[]}, False),
    ({"paths":["large.txt", "short.txt", "large.txt"], "max_bytes_total":200000, "max_bytes_per_file":100000}, True),
    ({"paths":["large.txt", "short.txt", "large.txt"], "max_bytes_total":100000, "max_bytes_per_file":70000, "line_numbers":True}, True),
]

def run(binary, root):
    export = {"slot":"tool","module_id":"file_tools"}
    binding = {**export,"contract_version":"v7","composition":"ordered_many",
               "module_config":{},"host_features":[]}
    messages = [{"jsonrpc":"2.0","id":"h:7:0","method":"initialize",
                 "params":{"protocol_version":"v3","component_id":"fixture","exports":[binding]}}]
    for n, (args, _) in enumerate(CASES, 1):
        id_ = f"h:7:{n}"
        messages.append({"jsonrpc":"2.0","id":id_,"method":"invoke","params":{
            "export":export,"lineage":{"root_invocation_id":id_,"parent_invocation_id":None,"depth":0},
            "params":{"call":{"id":f"fixture-{n}","name":"read_many_files",
                              "args":args,"surface":"function","raw_arguments":None},
                      "cwd":str(root),"attribution":{"execution_id":"00000000-0000-0000-0000-000000000001",
                                                     "agent":None},
                      "skills":{"disabled":[],"packages":[]}}}})
    frames = []
    with subprocess.Popen([binary], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            for message in messages:
                child.stdin.write((json.dumps(message,ensure_ascii=False)+"\n").encode())
                child.stdin.flush()
                raw = child.stdout.readline()
                frame = json.loads(raw)
                assert frame["id"] == message["id"] and "error" not in frame, frame
                frames.append(raw)
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    result = [json.loads(raw)["result"]["result"] for raw in frames[1:]]
    assert [row["ok"] for row in result] == [success for _, success in CASES]
    assert [row["path"] for row in result[0]["metadata"]["files"]] == PATHS
    assert result[1]["metadata"]["truncated"]
    assert result[2]["metadata"]["file_count"] == 20
    assert "only strings" in result[3]["error"]
    assert "at most 20" in result[4]["error"]
    assert "at least one path" in result[5]["error"]
    assert [row["original_bytes"] for row in result[6]["metadata"]["files"]] == [72000, 2, 72000]
    assert "== short.txt ==\nok" in result[6]["output"]
    assert "== short.txt ==\n1\tok" in result[7]["output"]
    assert result[7]["metadata"]["truncated"]
    return frames

old, new = [Path(arg).resolve(strict=True) for arg in sys.argv[1:]]
with tempfile.TemporaryDirectory(prefix="proteus-file-tools-fixture-") as directory:
    root = Path(directory)
    (root / PATHS[0]).write_text("Ж🦀" * 10 + "\nnext\n")
    (root / PATHS[1]).write_text("first\nsecond\n")
    (root / "large.txt").write_text("Ж🦀" * 12000)
    (root / "short.txt").write_text("ok")
    before, after = (run(binary, root) for binary in (old, new))
    assert before == after
    print(f"{len(after)} byte-identical frames for {len(CASES)} read_many_files cases")
