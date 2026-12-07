#!/usr/bin/env python3
"""Reproduce the aggregate-cap orphan on the existing unpatched SDK worker."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from uuid import UUID, uuid4


def digest(bytes_):
    return hashlib.sha256(bytes_).hexdigest()


def probe(binary, backend, worker, encode):
    with tempfile.TemporaryDirectory(prefix="pr13-ledger-red-") as temp:
        root = Path(temp).resolve()
        config = root / "config"
        workspace = root / "workspace"
        config.mkdir()
        workspace.mkdir()
        with worker(binary, backend, root) as rpc:
            d = rpc({"operation": "create", "config_root": str(config),
                     "workspace_path": str(workspace), "session_id": str(uuid4()),
                     "parent_session_id": None})["descriptor"]
            lease = rpc({"operation": "acquire_writer", "session": d["session"]})["lease"]
            current_request = {
                "operation": "compare_exchange_metadata", "lease": lease, "key": "settings",
                "operation_id": str(UUID(int=1)), "expected_etag": None, "value": {"value": "current"},
            }
            current = rpc(current_request)["document"]
            state = Path(d["local_path"]).resolve()
            assert config in state.parents
            ledger = state / ".storage-metadata.json"
            original = json.loads(ledger.read_text())
            absent = "fixture-tombstone"
            original["documents"][absent] = None
            base = len(encode(original))
            entry = {"request_sha256": digest(encode([absent, None, None])), "document": None}
            original["receipts"][str(UUID(int=2))] = entry
            entry_size = len(encode(original)) - base
            limit = 16 * 1024 * 1024
            count = (limit - base) // entry_size
            for i in range(3, count + 2):
                original["receipts"][str(UUID(int=i))] = entry
            full = encode(original)
            assert 0 <= limit - len(full) < entry_size
            ledger.write_bytes(full)
            value = {"value": "must not create an object"}
            obj = state / ".metadata-objects" / f"{digest(encode(value))}.json"
            assert not obj.exists()
            rpc({**current_request, "operation_id": str(UUID(int=1 << 96)),
                 "expected_etag": current["etag"], "value": value},
                "metadata document/operation ledger exceeds maximum")
            assert rpc(current_request)["document"] == current
            assert ledger.read_bytes() == full
            leaked = obj.exists()
            if leaked:
                assert obj.read_bytes() == encode(value)
            return {"backend": backend, "ledger_bytes_before": len(full),
                    "valid_tombstone_receipts": count, "ledger_unchanged": True,
                    "original_receipt_unchanged": True, "left_unreferenced_object": leaked}


def main(helper, binary, sha):
    binary = Path(binary).resolve(strict=True)
    with binary.open("rb") as file:
        assert hashlib.file_digest(file, "sha256").hexdigest() == sha
    spec = importlib.util.spec_from_file_location("metadata_cap_helper", helper)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    cases = [probe(binary, backend, reference.worker, reference.encode)
             for backend in ("jsonl", "sqlite")]
    print(json.dumps({"binary_sha256": sha, "cases": cases}, indent=2))
    return int(any(case["left_unreferenced_object"] for case in cases))


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
