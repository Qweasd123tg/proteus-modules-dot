"""Compare Context Pack workers on inert inputs and an isolated workspace."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ATTRIBUTION = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}
BUILDERS = {"simple": {"max_search_results": 0},
            "repo_aware": {"providers": []},
            "codex_context": {"providers": []}}


def run(binary, workspace, module, case):
    config = BUILDERS[module]
    if case == "defaults":
        config = {}
    elif case == "config-error":
        config = {**config, "fixture_unknown": True}
    elif case == "callback-error":
        config = {"search_provider": "fixture-search", "max_search_results": 1}
    with subprocess.Popen([binary], text=True, bufsize=1, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=workspace) as child:
        frames = []

        def send(message):
            child.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            child.stdin.flush()

        def read():
            frame = child.stdout.readline()
            assert frame, child.stderr.read()
            frames.append(frame)
            return json.loads(frame)

        target = {"slot": "context", "module_id": module}
        send({"id": "h:1:0", "method": "initialize", "params": {
            "protocol_version": "v3", "component_id": "context-fixture",
            "exports": [{**target, "contract_version": "v3", "composition": "select_one",
                         "module_config": config, "host_features": []}]}})
        assert read()["result"]["exports"][0]["module_id"] == module
        ident = "h:1:1"
        task = {"text": "контекст 🌱", "cwd": str(workspace)}
        if case == "input-error":
            task["text"] = []
        send({"id": ident, "method": "build", "params": {
            "export": target,
            "lineage": {"root_invocation_id": ident, "parent_invocation_id": None, "depth": 0},
            "params": {"task": task, "attribution": ATTRIBUTION}}})
        response = read()
        if case == "callback-error":
            assert response["method"] == "host.context.provide", response
            assert response["params"]["params"]["provider_id"] == "fixture-search"
            send({"id": response["id"], "error": {"code": -32602, "message": "fixture unavailable"}})
            response = read()
            assert "fixture unavailable" in str(response), response
        assert response["id"] == ident, response
        if case == "config-error":
            assert "unknown field `fixture_unknown`" in response["error"]["message"], response
        elif case == "input-error":
            assert "invalid type" in response["error"]["message"], response
        else:
            assert isinstance(response["result"]["result"]["chunks"], list), response
        child.stdin.close()
        assert child.wait(timeout=5) == 0, child.stderr.read()
        return frames


if __name__ == "__main__":
    stock, patched = (Path(path).resolve() for path in sys.argv[1:])
    scenarios = [(module, case) for module in BUILDERS
                 for case in ("config", "defaults", "config-error", "input-error")]
    scenarios.append(("simple", "callback-error"))
    checked = 0
    with tempfile.TemporaryDirectory(prefix="proteus-context-pack-") as tmp:
        for module, case in scenarios:
            baseline = run(stock, Path(tmp), module, case)
            result = run(patched, Path(tmp), module, case)
            assert baseline == result, (module, case, baseline, result)
            checked += len(result)
    print(json.dumps({"scenarios": len(scenarios), "byte_identical_frames": checked}))
