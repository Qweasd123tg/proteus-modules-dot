"""Compare raw v3 frames from two shipping rg-search worker binaries."""
import hashlib
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

ATTR = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}


def run(binary, root):
    module = "rg_search"
    frames = []
    with subprocess.Popen(
        [binary.resolve()], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as child:
        replies = queue.Queue()
        def read():
            for line in child.stdout:
                replies.put(line)
            replies.put(None)
        reader = threading.Thread(target=read, daemon=True)
        reader.start()

        def call(method, params, slot=None, ok=True):
            identity = f"h:7:{len(frames)}"
            if slot:
                params = {
                    "export": {"slot": slot, "module_id": module},
                    "lineage": {"root_invocation_id": identity, "parent_invocation_id": None, "depth": 0},
                    "params": params,
                }
            request = {"jsonrpc": "2.0", "id": identity, "method": method, "params": params}
            child.stdin.write((json.dumps(request, ensure_ascii=False) + "\n").encode())
            child.stdin.flush()
            line = replies.get(timeout=10)
            assert line, f"worker exited on {method}"
            frames.append(line)
            response = json.loads(line)
            assert response["id"] == identity
            if ok:
                assert "result" in response and "error" not in response, response
                return response["result"]
            assert "error" in response, response
            return response["error"]

        def tool(name, args, ok=True):
            return call("invoke", {
                "call": {"id": f"call-{len(frames)}", "name": name, "args": args,
                         "surface": "function", "raw_arguments": None},
                "cwd": str(root), "attribution": ATTR, "skills": {"disabled": [], "packages": []},
            }, "tool", ok)

        def provide(metadata, ok=True):
            return call("provide", {
                "input": {"provider_id": module, "task": {"text": "fixture", "cwd": str(root)},
                          "metadata": metadata},
                "attribution": ATTR, "skills": {"disabled": [], "packages": []},
            }, "context_provider", ok)

        slots = [("tool", "v7"), ("context_provider", "v4")]
        try:
            declared = call("initialize", {
                "protocol_version": "v3", "component_id": "memory-fixture",
                "exports": [
                    {"slot": slot, "module_id": module, "contract_version": version,
                     "composition": "ordered_many", "module_config": {},
                     "host_features": []}
                    for slot, version in slots
                ],
            })
            assert len(declared["exports"]) == len(slots)
            tools = call("list", None, "tool")["result"]
            names = {tool["spec"]["name"] for tool in tools}
            assert "search" in names
            query = {"text": "Ключ", "cwd": str(root), "max_results": 2,
                     "use_case": None, "starts_with": ["src"], "ends_with": [".rs"]}
            result = tool("search", {"query": "Ключ", "max_results": 2,
                                     "starts_with": ["src"], "ends_with": [".rs"]})["result"]
            assert result["output"] == "src/code.rs:1: Ключ первый\nsrc/code.rs:2: Ключ второй", result
            chunks = result["metadata"]["chunks"]
            assert len(chunks) == 2
            assert provide(query)["result"] == chunks
            assert provide({**query, "text": "no-matches"})["result"] == []
            empty = tool("search", {"query": "no-matches"})["result"]
            assert empty["output"] == "(no matches)" and empty["metadata"]["chunks"] == []
            child.stdin.close()
            assert child.wait(timeout=8) == 0
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
    return b"".join(frames), len(frames)


def main():
    stock, changed = map(Path, sys.argv[1:])
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "src").mkdir()
        (root / "src/code.rs").write_text("Ключ первый\nКлюч второй\n", encoding="utf-8")
        (root / "unrelated.txt").write_text("Ключ вне src\n", encoding="utf-8")
        before, frames = run(stock, root)
        after, _ = run(changed, root)
        assert before == after
        print(frames, "byte-identical raw frames", hashlib.sha256(after).hexdigest())


if __name__ == "__main__":
    main()
