"""Run both Context Pack modes on the same synthetic bounded file."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def exercise(binary, workspace, module):
    target = {"slot": "context", "module_id": module}
    config = {
        "providers": ["project_instructions", "manifest"],
        "project_instruction_files": ["AGENTS.md"],
        "manifest_files": ["Fixture.toml"],
        "max_bytes_per_file": 3,
    }
    if module == "codex_context":
        config["project_doc_max_bytes"] = 3
    with subprocess.Popen([binary], cwd=workspace, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        def rpc(payload):
            child.stdin.write(json.dumps({"jsonrpc": "2.0", **payload}).encode() + b"\n")
            child.stdin.flush()
            raw = child.stdout.readline()
            assert raw, child.stderr.read()
            return raw

        init = rpc({"id": "h:1:0", "method": "initialize", "params": {
            "protocol_version": "v3", "component_id": "file-decode-fixture",
            "exports": [{**target, "contract_version": "v3", "composition": "select_one",
                         "module_config": config, "host_features": []}],
        }})
        assert json.loads(init)["result"]["exports"][0]["module_id"] == module
        call = "h:1:1"
        frame = rpc({"id": call, "method": "build", "params": {
            "export": target, "lineage": {"root_invocation_id": call,
                                          "parent_invocation_id": None, "depth": 0},
            "params": {"task": {"text": "fixture", "cwd": str(workspace)},
                       "attribution": {"execution_id": "00000000-0000-0000-0000-000000000001",
                                       "agent": None}},
        }})
        chunks = json.loads(frame)["result"]["result"]["chunks"]
        instructions, manifest = chunks[-2:]
        assert instructions["path"] == "AGENTS.md", instructions
        assert manifest["path"] == "Fixture.toml" and manifest["content"] == "A�", manifest
        expected = (f"# AGENTS.md instructions for {workspace}/\n\n<INSTRUCTIONS>\nA\n</INSTRUCTIONS>"
                    if module == "codex_context" else "A�")
        assert instructions["content"] == expected, instructions
        child.stdin.close()
        assert child.wait(timeout=5) == 0
        return [init, frame]


if __name__ == "__main__":
    before, after = (Path(value).resolve() for value in sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix="proteus-context-decoding-") as directory:
        workspace = Path(directory).resolve()
        for name in ["AGENTS.md", "Fixture.toml"]:
            (workspace / name).write_text("A🦀Z", encoding="utf8")
        for module in ["repo_aware", "codex_context"]:
            assert exercise(before, workspace, module) == exercise(after, workspace, module)
    print("2 builders; 4 byte-identical worker frames on split UTF-8")
