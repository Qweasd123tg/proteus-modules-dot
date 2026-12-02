"""Verify both text policies over two actual Context Pack worker binaries."""
import json
import pathlib
import subprocess
import sys
import tempfile


def frames(binary, root, module, limit, expected):
    export = {"slot": "context", "module_id": module}
    budget_key = "max_bytes_per_file" if module == "repo_aware" else "project_doc_max_bytes"
    messages = [
        {"id": "h:7:0", "method": "initialize", "params": {
            "protocol_version": "v3", "component_id": "file-decode-fixture", "exports": [{
                **export, "contract_version": "v3", "composition": "select_one", "host_features": [],
                "module_config": {"providers": ["project_instructions"],
                                  "project_instruction_files": ["fixture.txt"], budget_key: limit},
            }],
        }},
        {"id": "h:7:1", "method": "build", "params": {
            "export": export,
            "lineage": {"root_invocation_id": "h:7:1", "parent_invocation_id": None, "depth": 0},
            "params": {"task": {"cwd": str(root), "text": "Synthetic fixture"},
                       "attribution": {"execution_id": "00000000-0000-0000-0000-000000000001",
                                       "agent": None}},
        }},
    ]
    with subprocess.Popen([binary], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        replies = []
        try:
            for message in messages:
                child.stdin.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode())
                child.stdin.flush()
                replies.append(child.stdout.readline())
            assert json.loads(replies[0])["result"]["exports"][0]["module_id"] == module
            chunks = json.loads(replies[1])["result"]["result"]["chunks"]
            [text] = [chunk["content"] for chunk in chunks
                      if chunk["source"].endswith(":project_instructions")]
            if module == "codex_context":
                text = text.split("<INSTRUCTIONS>\n", 1)[1].split("\n</INSTRUCTIONS>", 1)[0]
            assert text == expected, (module, limit, text, expected)
            child.stdin.close()
            assert child.wait(timeout=10) == 0
            return replies
        finally:
            if child.poll() is None:
                child.kill()


before, after = (pathlib.Path(x).resolve(strict=True) for x in sys.argv[1:])
total = 0
with tempfile.TemporaryDirectory(prefix="proteus-file-decode-") as tmp:
    root = pathlib.Path(tmp).resolve()
    for data, limit, lossy, prefix in (
        ("A🦀Z".encode(), 100, "A🦀Z", "A🦀Z"),
        ("A🦀Z".encode(), 3, "A�", "A"),
        (bytes([65, 255, 90]), 100, "A�Z", "A"),
    ):
        (root / "fixture.txt").write_bytes(data)
        for module, expected in (("repo_aware", lossy), ("codex_context", prefix)):
            old, new = (frames(binary, root, module, limit, expected) for binary in (before, after))
            assert old == new, (data, limit, module)
            total += len(new)
print(total, "byte-identical replies")
