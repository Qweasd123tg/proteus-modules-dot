"""Compare two real Plan Tool workers on inert local plan arguments."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

STATUSES = ["pending", "completed", "in_progress"]
LARGE = [{"step":f"Шаг {i} 🦀", "status":STATUSES[i % 3]} for i in range(3001)]
CASES = [{"plan": LARGE, "explanation": "fixture\n	"},
         {"plan": []}, {"plan":[{"step":"", "status":"pending"}]},
         {"plan":[{"step":"x", "status":"done"}]},
         {"plan":[{"step":"x", "status":"pending", "extra":True}]}]

def run(binary, root):
    export = {"slot":"tool", "module_id":"plan_tool"}
    binding = {**export, "contract_version":"v7", "composition":"ordered_many",
               "module_config":{}, "host_features":[]}
    messages = [{"jsonrpc":"2.0", "id":"h:7:0", "method":"initialize",
                 "params":{"protocol_version":"v3", "component_id":"fixture", "exports":[binding]}}]
    for sequence,args in enumerate(CASES, 1):
        identity=f"h:7:{sequence}"
        messages.append({"jsonrpc":"2.0", "id":identity, "method":"invoke", "params":{
            "export":export, "lineage":{"root_invocation_id":identity,"parent_invocation_id":None,"depth":0},
            "params":{"call":{"id":f"fixture-{sequence}", "name":"update_plan", "args":args,
                              "surface":"function", "raw_arguments":None},
                      "cwd":str(root), "attribution":{"execution_id":"00000000-0000-0000-0000-000000000001",
                                                     "agent":None},
                      "skills":{"disabled":[], "packages":[]}}}})
    raw = []
    with subprocess.Popen([binary], cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        try:
            for message in messages:
                child.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode())
                child.stdin.flush()
                raw.append(child.stdout.readline())
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    frames = [json.loads(line) for line in raw]
    assert [f["id"] for f in frames] == [m["id"] for m in messages]
    plans=[f["result"]["result"] for f in frames[1:]]
    assert [p["ok"] for p in plans] == [True, True, True, False, False]
    assert plans[0]["metadata"] == {"plan":LARGE, "explanation":CASES[0]["explanation"],
                                    "pending":1001, "completed":1000, "in_progress":1000}
    assert plans[1]["metadata"]["plan"] == []
    return b"".join(raw), len(frames)

old,new=[Path(p).resolve(strict=True) for p in sys.argv[1:]]
with tempfile.TemporaryDirectory() as directory:
    before,n=run(old,Path(directory))
    after,_=run(new,Path(directory))
    assert before==after
    print(f"{n} byte-identical raw records for five plan cases")
