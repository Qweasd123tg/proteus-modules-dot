"""Check raw v3 exchanges with both real stock/candidate memory worker binaries."""
import hashlib
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

ATTR = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}


def run(binary, root, module, store_path):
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

        try:
            declared = call("initialize", {
                "protocol_version": "v3", "component_id": "memory-fixture",
                "exports": [
                    {"slot": slot, "module_id": module, "contract_version": version,
                     "composition": "ordered_many", "module_config": {"path": str(store_path)},
                     "host_features": []}
                    for slot, version in [("tool", "v7"), ("context_provider", "v4")]
                ],
            })
            assert len(declared["exports"]) == 2
            tools = call("list", None, "tool")["result"]
            assert {tool["spec"]["name"] for tool in tools} == {"remember_fact", "recall_memory"}
            invalid = tool("remember_fact", {"kind": "fact", "content": " "}, False)
            assert "remember_fact" in invalid["message"], invalid
            assert "invalid memory provider query" in provide({"limit": "wrong"}, False)["message"]
            text = "fixture Пример 🧪"
            metadata = {"evidence": {"ordered": [1, False, "雪"]}}
            stored = tool("remember_fact", {"kind": "fact", "content": text, "metadata": metadata})["result"]
            assert stored["ok"]
            recalled = tool("recall_memory", {"query": "fixture", "limit": 5})["result"]
            assert recalled["output"] == f"fact: {text}"
            assert recalled["metadata"]["items"][0]["metadata"] == metadata
            assert tool("recall_memory", {"query": "", "limit": 0})["result"]["output"] == "(no memories)"
            hints = provide({"text": "fixture", "limit": 5})["result"]
            assert len(hints) == 1 and hints[0]["source"] == "memory:fact"
            assert hints[0]["content"] == text and hints[0]["metadata"] == metadata
            assert store_path.is_file()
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
        for module, name in (
            ("jsonl_memory", "proteus-memory-pack-module"),
            ("sqlite_memory", "proteus-sqlite-memory-module"),
        ):
            store_path = root / "selected" / f"{module}.db"
            before, frames = run(stock / name, root, module, store_path)
            # Only remove the known synthetic store within the private fixture.
            store_path.unlink()
            after, _ = run(changed / name, root, module, store_path)
            assert before == after
            print(module, frames, len(after), hashlib.sha256(after).hexdigest())


if __name__ == "__main__":
    main()
