"""Compare the shipping Context Pack on nondefault shared-provider settings."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ATTR = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}
SETTINGS = {
    "providers": ["manifest", "repo_tree", "memory", "search"],
    "manifest_files": ["Custom.toml", "TooBig.toml"],
    "max_bytes_per_file": 32,
    "repo_tree_max_entries": 15,
    "repo_tree_max_depth": 0,
    "repo_tree_skip_entries": ["omit_this"],
    "memory_provider": "fixture-recall",
    "memory_limit": 2,
    "search_provider": "fixture-search",
    "max_search_results": 1,
}


def exercise(binary, workspace, module):
    target = {"slot": "context", "module_id": module}
    with subprocess.Popen([binary], text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, cwd=workspace) as child:
        frames = []

        def send(frame):
            child.stdin.write(json.dumps({"jsonrpc": "2.0", **frame}) + "\n")
            child.stdin.flush()

        def read():
            line = child.stdout.readline()
            assert line, child.stderr.read()
            frames.append(line)
            return json.loads(line)

        send({"id": "h:1:0", "method": "initialize", "params": {
            "protocol_version": "v3", "component_id": "config-parity",
            "exports": [{**target, "contract_version": "v3", "composition": "select_one",
                         "module_config": SETTINGS, "host_features": []}]}})
        assert read()["result"]["exports"][0]["module_id"] == module
        invocation = "h:1:1"
        send({"id": invocation, "method": "build", "params": {
            "export": target, "lineage": {"root_invocation_id": invocation,
            "parent_invocation_id": None, "depth": 0},
            "params": {"task": {"text": "needle", "cwd": str(workspace)}, "attribution": ATTR}}})
        for name, body in (("fixture-recall", {"limit": 2, "text": "needle"}),
                           ("fixture-search", {"max_results": 1, "text": "needle"})):
            request = read()
            assert request.get("method") == "host.context.provide", request
            params = request["params"]["params"]
            assert params["provider_id"] == name
            assert all(params["metadata"][key] == value for key, value in body.items())
            send({"id": request["id"], "result": [
                {"source": name, "content": name, "render_mode": "source_annotated", "metadata": {"synthetic": True}}]})
        result = read()
        assert result["id"] == invocation
        chunks = result["result"]["result"]["chunks"]
        assert [row["source"].split(":")[1] for row in chunks][-5:] == [
            "manifest", "manifest", "repo_tree", "fixture-recall", "search"], chunks
        assert chunks[-5]["path"] == "Custom.toml", chunks[-5]
        assert chunks[-5]["content"] == "fixture = true\n"
        assert chunks[-4]["path"] == "TooBig.toml" and chunks[-4]["content"] == "x" * 32
        assert "omit_this" not in chunks[-3]["content"]
        assert "nested/deep.txt" not in chunks[-3]["content"]
        assert "nested" in chunks[-3]["content"]
        child.stdin.close()
        assert child.wait(timeout=5) == 0, child.stderr.read()
        return frames


if __name__ == "__main__":
    before, after = map(lambda item: Path(item).resolve(), sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix="proteus-borrow-provider-config-") as path:
        root = Path(path)
        (root / "Custom.toml").write_text("fixture = true\n")
        (root / "TooBig.toml").write_text("x" * 100)
        for folder, name in (("nested", "deep.txt"), ("omit_this", "excluded.txt")):
            (root / folder).mkdir()
            (root / folder / name).write_text("fixture")
        for module in ("repo_aware", "codex_context"):
            assert exercise(before, root, module) == exercise(after, root, module)
    print("2 builders; 8 exact worker frames with nondefault settings")
