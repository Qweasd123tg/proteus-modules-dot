#!/usr/bin/env python3
"""Existing session_storage/v2 document cap over the real packaged SDK worker."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import tempfile
import time
from uuid import uuid4


MAX_VALUE = 1024 * 1024
MAX_FRAME = 2 * MAX_VALUE
TIMEOUT = 10


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def read_frame(out):
    deadline = time.monotonic() + TIMEOUT
    buf = bytearray()
    with selectors.DefaultSelector() as selector:
        selector.register(out, selectors.EVENT_READ)
        while True:
            left = deadline - time.monotonic()
            require(left > 0 and selector.select(left), "SDK reply timeout")
            chunk = os.read(out.fileno(), 32768)
            require(chunk, "unexpected worker EOF")
            buf.extend(chunk)
            require(len(buf) <= MAX_FRAME, "SDK reply exceeds fixture frame limit")
            split = chunk.find(b"\n")
            if split != -1:
                require(split == len(chunk) - 1, "unexpected additional frame")
                return json.loads(buf)


@contextmanager
def worker(binary, backend, cwd):
    with tempfile.TemporaryFile() as stderr:
        p = subprocess.Popen([str(binary)], cwd=cwd, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=stderr,
                             env={"PATH": os.defpath, "HOME": str(cwd)})
        count = 0
        export = {"slot": "session_storage", "module_id": backend}
        version = {"contract_version": "v2", "composition": "select_one"}
        component = "pr13-cap"

        def call(params, expect_error=None, initialize=False):
            nonlocal count
            ident = f"h:1:{count}"
            count += 1
            if not initialize:
                params = {"export": export, "params": params,
                          "lineage": {"root_invocation_id": ident,
                                      "parent_invocation_id": None, "depth": 0}}
            frame = encode({"jsonrpc": "2.0", "id": ident, "params": params,
                            "method": "initialize" if initialize else "execute"})
            require(len(frame) + 1 <= MAX_FRAME, "SDK request exceeds fixture frame limit")
            p.stdin.write(frame + b"\n")
            p.stdin.flush()
            reply = read_frame(p.stdout)
            require(reply.get("id") == ident and reply.get("jsonrpc") == "2.0", "bad reply identity")
            if expect_error:
                require(set(reply) == {"jsonrpc", "id", "error"}
                        and reply["error"]["code"] == -32000
                        and reply["error"]["message"] == expect_error, "wrong rejection")
                return None
            require(set(reply) == {"jsonrpc", "id", "result"}, f"SDK failure: {str(reply)[:500]}")
            return reply["result"]

        try:
            got = call({"protocol_version": "v3", "component_id": component,
                        "exports": [{**export, **version, "module_config": {},
                                     "host_features": []}]}, initialize=True)
            [admitted] = got["exports"]
            require(got["protocol_version"] == "v3" and got["component_id"] == component
                    and all(admitted[k] == v for k, v in {**export, **version}.items())
                    and admitted["module_features"] == [], "wrong native SDK export")
            yield call
            p.stdin.close()
            require(p.wait(timeout=TIMEOUT) == 0 and not p.stdout.read(1), "failed clean exit")
        except Exception as e:
            if p.poll() is None:
                p.kill()
                p.wait()
            stderr.seek(0)
            tail = stderr.read(2048).decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"{backend}: {e}; worker stderr: {tail or '(empty)'}") from e
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdin.close()
            p.stdout.close()


def digest_tree(directory):
    files = [directory / ".storage-metadata.json", *sorted(
        (directory / ".metadata-objects").glob("*.json"))]
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def prove_cap(binary, backend):
    with tempfile.TemporaryDirectory(prefix=f"pr13-{backend}-cap-") as dirname:
        root = Path(dirname).resolve()
        config, work = root / "config", root / "work"
        config.mkdir()
        work.mkdir()
        key = "pr13-synthetic-cap"
        allowed = "é" * ((MAX_VALUE - 2) // 2)
        oversized = allowed + "a"
        require((len(encode(allowed)), len(encode(oversized))) == (MAX_VALUE, MAX_VALUE + 1),
                "fixture must cross the encoded UTF-8 size limit by exactly one byte")
        with worker(binary, backend, root) as rpc:
            descriptor = rpc({"operation": "create", "config_root": str(config),
                              "workspace_path": str(work), "session_id": str(uuid4()),
                              "parent_session_id": None})["descriptor"]
            session = descriptor["session"]
            directory = Path(descriptor["local_path"]).resolve()
            require(config in directory.parents, "unexpected fixture session location")
            lease = rpc({"operation": "acquire_writer", "session": session})["lease"]

            def cas(op, expected, value):
                return {"operation": "compare_exchange_metadata", "lease": lease,
                        "operation_id": op, "key": key, "expected_etag": expected, "value": value}

            read = {"operation": "read_metadata", "session": session, "key": key}
            first_req = cas(str(uuid4()), None, {"value": "fixture baseline"})
            first = rpc(first_req)["document"]
            before = digest_tree(directory)
            op = str(uuid4())
            rpc(cas(op, first["etag"], oversized), "storage metadata is too large")
            require(digest_tree(directory) == before, "oversized request changed metadata files")
            require(rpc(read)["document"] == first, "oversized request changed current metadata")
            require(rpc(first_req)["document"] == first, "oversized request affected original receipt")
            # The rejected operation never got a receipt. The same ID with a
            # valid value is still eligible for its first successful CAS.
            last = rpc(cas(op, first["etag"], allowed))["document"]
            require(last["value"] == allowed and last["etag"] != first["etag"],
                    "exact-limit value not accepted as a distinct revision")
            require(rpc({"operation": "release_writer", "lease": lease})["result"] == "done",
                    "failed to release fixture writer")
        with worker(binary, backend, root) as cold:
            require(cold(read)["document"] == last, "exact-limit state differed after clean reopen")
        return {"backend": backend, "oversize_bytes_rejected": MAX_VALUE + 1,
                "accepted_bytes": MAX_VALUE, "rejected_attempt_preserved_files": True,
                "original_receipt_preserved": True, "rejected_id_reusable": True,
                "clean_reopen": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    binary = args.bin.resolve(strict=True)
    with binary.open("rb") as handle:
        sha = hashlib.file_digest(handle, "sha256").hexdigest()
    require(sha == args.sha256.lower(), f"unexpected worker SHA-256 {sha}")
    cases = [prove_cap(binary, backend) for backend in ["jsonl", "sqlite"]]
    print(json.dumps({"scope": "session_storage/v2 document byte cap",
                      "binary_sha256": sha, "cases": cases}, indent=2))


if __name__ == "__main__":
    main()
