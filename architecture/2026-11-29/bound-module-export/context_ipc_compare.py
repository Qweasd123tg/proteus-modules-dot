import json
from pathlib import Path
import subprocess
import sys
import tempfile

configs = {
    "simple": {"max_search_results": 0},
    "repo_aware": {"providers": ["project_instructions"], "project_instruction_files": ["REPO.md"]},
    "codex_context": {"providers": ["project_instructions"], "project_instruction_files": ["CODEX.md"]},
}
execution = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}

def binding(module_id, config):
    return dict(slot="context", module_id=module_id, contract_version="v3", composition="select_one",
                module_config=config, host_features=[])

def rpc(ident, method, params):
    return {"jsonrpc":"2.0", "id":ident, "method":method, "params":params}

def init(ids):
    return rpc("h:1:0", "initialize", {"protocol_version":"v3", "component_id":"typed-binding-fixture",
               "exports":[binding(key, configs.get(key,{})) for key in ids]})

def invoke(ident, module, method, params):
    return rpc(ident, method, {"export":{"slot":"context","module_id":module},
                              "lineage":{"root_invocation_id":ident,"parent_invocation_id":None,"depth":0},
                              "params":params})

def compare_binary(binary, workspace):
    results = []
    for ids in [list(configs)[:1], ["repo_aware"], ["codex_context"], list(configs)]:
        with subprocess.Popen([binary], text=True, bufsize=1, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=workspace) as child:
            def send(row):
                child.stdin.write(json.dumps(row) + "\n")
                child.stdin.flush()
            def read():
                raw = child.stdout.readline()
                if not raw:
                    raise RuntimeError(child.stderr.read())
                return json.loads(raw)
            send(init(ids))
            hello = read()
            assert hello["result"]["protocol_version"] == "v3"
            assert sorted(e["module_id"] for e in hello["result"]["exports"]) == sorted(ids)
            sequence = 1
            expected = {}
            order = ids if len(ids) == 1 else ["repo_aware","simple","codex_context","simple","repo_aware","codex_context"]
            for module in order:
                ident = f"h:1:{sequence}"
                text = f"task request {sequence}"
                sequence += 1
                send(invoke(ident, module, "build",
                            {"task":{"text":text, "cwd":str(workspace)}, "attribution":execution}))
                expected[ident] = (module, text)
            malformed = f"h:1:{sequence}"
            send(invoke(malformed, ids[0], "build", {"task":{"text":"missing cwd"}, "attribution":execution}))
            replies = {}
            for _ in range(len(expected) + 1):
                reply = read()
                ident = reply.pop("id")
                if ident == malformed:
                    assert "cwd" in reply["error"]["message"], reply
                else:
                    module, text = expected[ident]
                    bundle = reply["result"]["result"]
                    contents = [chunk["content"] for chunk in bundle["chunks"]]
                    if module == "simple":
                        assert contents == [text], bundle
                    elif module == "repo_aware":
                        assert any("rule from REPO only" in c for c in contents), bundle
                        assert not any("rule from CODEX only" in c for c in contents), bundle
                    else:
                        assert any("rule from CODEX only" in c for c in contents), bundle
                        assert not any("rule from REPO only" in c for c in contents), bundle
                replies[ident] = reply
            child.stdin.close()
            assert child.wait(timeout=5) == 0, child.stderr.read()
            results.extend([hello, *[replies[k] for k in sorted(replies)]])
    unknown = subprocess.run([binary], input=json.dumps(init(["unadvertised"]))+"\n",
                             text=True, capture_output=True, cwd=workspace, timeout=5)
    assert unknown.returncode != 0 and not unknown.stdout and "has no context module" in unknown.stderr
    results.append({"status":unknown.returncode,"stderr":unknown.stderr})
    return results

def main(stock, patched):
    stock = str(Path(stock).resolve())
    patched = str(Path(patched).resolve())
    with tempfile.TemporaryDirectory(prefix="bound-context-pack-") as tmp:
        workspace = Path(tmp)
        (workspace / "REPO.md").write_text("rule from REPO only\n")
        (workspace / "CODEX.md").write_text("rule from CODEX only\n")
        before, after = [compare_binary(binary, workspace) for binary in (stock,patched)]
    assert before == after, [(a,b) for a,b in zip(before,after) if a!=b]
    print(f"{len(after)} equal outcomes for isolated and interleaved exports, including malformed and unknown")

if __name__ == "__main__":
    main(*sys.argv[1:])
