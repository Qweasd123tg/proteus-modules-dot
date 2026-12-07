#!/usr/bin/env python3
"""Cold-reopen matrix for the two packaged Proteus memory Tool SDK workers."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import tempfile
import time
from uuid import uuid4


FACT = {
    "kind": "fact",
    "content": "PR13 synthetic fixture: the example label is amber.",
    "metadata": {"source": "stdio-matrix", "schema": 1},
}
MAX_FRAME = 1024 * 1024


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def read_reply(out, timeout):
    deadline = time.monotonic() + timeout
    buf = bytearray()
    with selectors.DefaultSelector() as selector:
        selector.register(out, selectors.EVENT_READ)
        while b"\n" not in buf:
            left = deadline - time.monotonic()
            require(left > 0 and selector.select(left),
                    "SDK response timed out")
            part = os.read(out.fileno(), 8192)
            require(part, "unexpected SDK EOF before complete response")
            buf.extend(part)
            require(len(buf) <= MAX_FRAME, "SDK response exceeds matrix frame limit")
    line, _, extra = buf.partition(b"\n")
    require(not extra, "unexpected second frame (no callbacks/events allowed)")
    return json.loads(line)


def request(proc, timeout, ident, method, params):
    frame = {"jsonrpc": "2.0", "id": ident, "method": method, "params": params}
    proc.stdin.write(json.dumps(frame, separators=(",", ":")).encode("utf-8") + b"\n")
    proc.stdin.flush()
    reply = read_reply(proc.stdout, timeout)
    require(isinstance(reply, dict) and set(reply) == {"jsonrpc", "id", "result"}
            and reply["jsonrpc"] == "2.0" and reply["id"] == ident,
            f"invalid or unsuccessful response to {method}: {reply!r}")
    return reply["result"]


def invoke_once(bin_path, module, workspace, path, tool, args, timeout):
    env = {"PATH": os.defpath, "HOME": str(workspace), "LANG": "C.UTF-8"}
    with tempfile.TemporaryFile() as stderr:
        proc = subprocess.Popen([str(bin_path)], cwd=workspace, env=env, bufsize=0,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
        try:
            export = {"slot": "tool", "module_id": module}
            version = {"contract_version": "v7", "composition": "ordered_many"}
            component = f"pr13-stdio-{module}"
            manifest = request(proc, timeout, "h:1:0", "initialize", {
                "protocol_version": "v3",
                "component_id": component,
                "exports": [{**export, **version,
                             "module_config": {"path": str(path)}, "host_features": []}],
            })
            require(isinstance(manifest, dict) and manifest.get("protocol_version") == "v3"
                    and manifest.get("component_id") == component,
                    f"unexpected SDK manifest: {manifest!r}")
            exports = manifest.get("exports")
            require(isinstance(exports, list) and len(exports) == 1
                    and isinstance(exports[0], dict)
                    and all(exports[0].get(k) == v for k, v in {**export, **version}.items())
                    and exports[0].get("module_features") == [],
                    f"unexpected SDK export: {exports!r}")
            call_id = str(uuid4())
            ident = "h:1:1"
            result = request(proc, timeout, ident, "invoke", {
                "export": export,
                "lineage": {"root_invocation_id": ident, "parent_invocation_id": None, "depth": 0},
                "params": {
                    "call": {"id": call_id, "name": tool, "args": args,
                             "surface": "function", "raw_arguments": None},
                    "cwd": str(workspace),
                    "attribution": {"execution_id": str(uuid4()), "agent": None},
                    "skills": {"disabled": [], "packages": []},
                },
            })
            require(isinstance(result, dict) and set(result) == {"result"}
                    and isinstance(result["result"], dict),
                    f"unexpected Tool SDK response: {result!r}")
            outcome = result["result"]
            require(outcome.get("call_id") == call_id and outcome.get("ok") is True
                    and outcome.get("error") is None, f"tool failed: {outcome!r}")
            # Close stdin only after the terminal response, then reap. Never count
            # a kill, timeout, or a reader started alongside the writer as a pass.
            proc.stdin.close()
            require(proc.wait(timeout=timeout) == 0, "worker did not exit cleanly on EOF")
            require(not proc.stdout.read(1), "unexpected output after terminal response")
            return outcome
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            stderr.seek(0)
            excerpt = stderr.read(2048).decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"{module}/{tool}: {error}; stderr: {excerpt or '(empty)'}") from error
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdin.close()
            proc.stdout.close()


def checked_binary(path, expected_sha):
    binary = path.resolve(strict=True)
    require(binary.is_file() and os.access(binary, os.X_OK), f"not executable: {binary}")
    with binary.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if expected_sha:
        require(expected_sha.lower() == digest, f"SHA-256 mismatch: {binary}, found {digest}")
    return binary, digest


def run_case(binary, digest, module, suffix, timeout):
    with tempfile.TemporaryDirectory(prefix=f"pr13-{module}-") as temp:
        cwd = Path(temp).resolve()
        same = cwd / f"retained.{suffix}"
        separate = cwd / f"separate.{suffix}"
        invoke_once(binary, module, cwd, same, "remember_fact", FACT, timeout)
        require(same.is_file(), f"{module}: configured writer path was ignored")
        query = {"query": "", "limit": 8}
        read_same = invoke_once(binary, module, cwd, same, "recall_memory", query, timeout)
        require(read_same.get("metadata") == {"items": [FACT]},
                f"{module}: expected exactly the original fact: {read_same!r}")
        read_other = invoke_once(binary, module, cwd, separate, "recall_memory", query, timeout)
        require(read_other.get("metadata") == {"items": []},
                f"{module}: different configured file was not empty: {read_other!r}")
    return {"module": module, "sha256": digest, "clean_worker_exits": 3,
            "sdk_tool_calls": 3, "same_path_item_count": 1, "distinct_path_item_count": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jsonl-bin", type=Path, required=True)
    parser.add_argument("--sqlite-bin", type=Path, required=True)
    parser.add_argument("--jsonl-sha256")
    parser.add_argument("--sqlite-sha256")
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds per SDK reply or process exit")
    args = parser.parse_args()
    if not 0.0 < args.timeout <= 120.0:
        parser.error("--timeout must be in (0, 120]")
    try:
        jb, jsha = checked_binary(args.jsonl_bin, args.jsonl_sha256)
        sb, ssha = checked_binary(args.sqlite_bin, args.sqlite_sha256)
        require(jsha != ssha, "expected two different standalone package binaries, not one aggregate worker")
        cases = [
            run_case(jb, jsha, "jsonl_memory", "jsonl", args.timeout),
            run_case(sb, ssha, "sqlite_memory", "sqlite", args.timeout),
        ]
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({"result": "pass", "scope": "configured_file", "cases": cases}, indent=2))


if __name__ == "__main__":
    main()
