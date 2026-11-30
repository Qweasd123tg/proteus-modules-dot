"""Compare raw v3 frames from the two shipping search worker binaries."""
import hashlib
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

ATTR = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}


def run(binary, root, module):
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

        slots = [("tool", "v7")]
        if module == "rg_search":
            slots.append(("context_provider", "v4"))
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
            if module == "rg_search":
                assert "search" in names
                query = {"text": "Ключ", "cwd": str(root), "max_results": 1,
                         "use_case": None, "starts_with": ["src"], "ends_with": [".rs"]}
                result = tool("search", {"query": "Ключ", "max_results": 1,
                                         "starts_with": ["src"], "ends_with": [".rs"]})["result"]
                get_chunks = result["metadata"]["chunks"]
                assert len(get_chunks) == 1, result
                assert get_chunks[0]["path"] == "src/code.rs"
                assert provide(query)["result"] == get_chunks
                assert provide({**query, "text": "no-matches"})["result"] == []
                assert provide({**query, "max_results": 0})["result"] == []
            else:
                assert {"grep", "find_files"} <= names
                matches = tool("grep", {"path": "src", "pattern": "Ключ", "max_results": 1})["result"]
                assert matches["ok"] and "Ключ первый" in matches["output"], matches
                no_hits = tool("grep", {"path": "src", "pattern": "no-matches"})["result"]
                assert no_hits["ok"], no_hits
                error = tool("grep", {"path": "src", "pattern": "("})["result"]
                assert not error["ok"] and "regex" in error["error"], error
                found = tool("find_files", {"path": "src", "pattern": "*.rs", "max_results": 1})["result"]
                assert found["ok"] and "code.rs" in found["output"], found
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
        for module, name in (
            ("rg_search", "proteus-rg-search-module"),
            ("file_tools", "proteus-file-tools-module"),
        ):
            before, frames = run(stock / name, root, module)
            after, _ = run(changed / name, root, module)
            assert before == after
            print(module, frames, len(after), hashlib.sha256(after).hexdigest())


if __name__ == "__main__":
    main()
