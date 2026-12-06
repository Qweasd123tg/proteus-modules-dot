#!/usr/bin/env python3
"""Private one-session v2 witness. No writer, callbacks, donor, or discovery."""
import hashlib
import hmac
import json
import re
import stat
import subprocess
import sys
import uuid
from pathlib import Path

MODULE = "archive-readonly"
EXPORT = {"slot": "session_storage", "module_id": MODULE}
BINDING = {**EXPORT, "contract_version": "v2", "composition": "select_one"}
RECORD_FIELDS = {
    "session_id", "record_id", "session_seq", "timestamp_ms",
    "execution_id", "thread_id", "turn_id",
}
MAX_FRAME = 17 << 20
PAGE_BUDGET = 4 << 20
MAX_RECEIPT = 1 << 20
HEX = re.compile(r"[0-9a-f]{64}")
WIRE_ID = re.compile(r"h:(0|[1-9][0-9]{0,19}):(0|[1-9][0-9]{0,19})")


class Reject(ValueError):
    pass


def require(condition, error):
    if not condition:
        raise Reject(error)


def in_shape(value, required, optional=()):
    return isinstance(value, dict) and set(required) <= value.keys() <= set(required) | set(optional)


def integer(value, upper=2**64 - 1):
    return type(value) is int and 0 <= value <= upper


def digest_ok(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def canonical_uuid(value):
    try:
        parsed = uuid.UUID(value)
        return bool(parsed.int) and str(parsed) == value
    except (TypeError, ValueError, AttributeError):
        return False


def parse_json(data):
    def no_duplicates(items):
        pairs = dict(items)
        require(len(pairs) == len(items), "duplicate JSON fields")
        return pairs

    def no_nonfinite(_):
        raise Reject("non-finite JSON number")

    return json.loads(data, object_pairs_hook=no_duplicates, parse_constant=no_nonfinite)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def canonical_path(raw, directory=False):
    path = Path(raw)
    require(path.is_absolute() and path.resolve(strict=True) == path, "expected exact canonical path")
    kind = path.lstat().st_mode
    require(stat.S_ISDIR(kind) if directory else stat.S_ISREG(kind), "bad fixture path type")
    return path


def read_fixture(extractor, db, receipt_path, expected_receipt_sha):
    require(digest_ok(expected_receipt_sha), "expected pinned receipt digest")
    with receipt_path.open("rb") as stream:
        raw = stream.read(MAX_RECEIPT + 1)
    require(len(raw) <= MAX_RECEIPT, "receipt byte limit")
    require(hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected_receipt_sha),
            "independent receipt digest mismatch")
    receipt = parse_json(raw)
    extracted = subprocess.run(
        [str(extractor), "extract", str(db), str(receipt_path)],
        check=True, capture_output=True, stdin=subprocess.DEVNULL,
        env={"LC_ALL": "C.UTF-8"}, timeout=25,
    ).stdout
    require(len(extracted) <= MAX_FRAME, "extract byte limit")
    with receipt_path.open("rb") as stream:
        require(stream.read(MAX_RECEIPT + 1) == raw, "pinned receipt changed during extract")
    document = parse_json(extracted)
    require(in_shape(document, {"manifest", "rows"}), "unexpected stage extract envelope")
    manifest = document["manifest"]
    require(isinstance(manifest, dict) and manifest == receipt["source_manifest"],
            "extract does not match pinned receipt")
    require(manifest.get("complete_session") is False
            and manifest.get("legacy_records_included") is True,
            "stage does not include the typed compatibility records")
    require(manifest.get("images") == [], "blob-bearing archive is not in this witness")
    sid = manifest.get("session_id")
    seq, rev = manifest.get("source_last_seq"), manifest.get("source_history_revision")
    require(canonical_uuid(sid) and integer(seq, 4096) and integer(rev),
            "invalid sealed session identity or revision")
    rows = document["rows"]
    require(isinstance(rows, list)
            and len(rows) == seq == manifest.get("row_count") == receipt.get("rows"),
            "sealed row count mismatch")
    identities = set()
    fingerprint = hashlib.sha256()
    records = []
    sizes = []
    for number, row in enumerate(rows, 1):
        require(isinstance(row, dict), "bad sealed row shape")
        legacy = row.get("legacy_record")
        source_sha = row.get("source_record_sha256")
        require(in_shape(legacy, RECORD_FIELDS | {"schema_version", "entry"})
                and legacy["schema_version"] == 21
                and type(legacy["session_seq"]) is int
                and legacy["session_seq"] == number
                and legacy["session_id"] == sid
                and canonical_uuid(legacy["record_id"])
                and legacy["record_id"] not in identities
                and all(k in row for k in RECORD_FIELDS)
                and encode({k: row[k] for k in RECORD_FIELDS}) ==
                    encode({k: legacy[k] for k in RECORD_FIELDS})
                and digest_ok(source_sha), "legacy row lost source identity")
        identities.add(legacy["record_id"])
        fingerprint.update(source_sha.encode("ascii"))
        records.append(legacy)
        sizes.append(len(encode(legacy)))
    require(fingerprint.hexdigest() == manifest.get("typed_records_sha256"),
            "legacy prefix source fingerprint mismatch")
    # The producer cross-checks the decoded typed-body SHA with the raw source
    # observer before sealing. The trusted verifier authenticates every byte;
    # Python must not substitute its own f64 canonicalization for that digest.
    return manifest, receipt["seal_sha256"], records, sizes


class Archive:
    def __init__(self, argv):
        require(len(argv) == 7, "usage: EXTRACTOR DB RECEIPT RECEIPT_SHA CONFIG WORKSPACE EMPTY_SESSION")
        extractor, db, receipt = [canonical_path(s) for s in argv[:3]]
        self.config, self.workspace, self.display = [canonical_path(p, True) for p in argv[4:]]
        require(self.display != self.config and self.display != self.workspace
                and self.display.is_relative_to(self.config)
                and not any(self.display.iterdir()), "need a fresh empty display-only session locator")
        self.manifest, self.seal, self.records, self.sizes = read_fixture(
            extractor, db, receipt, argv[3],
        )
        self.session = {"session_id": self.manifest["session_id"], "key": "verified-archive:" + self.seal}
        self.revision = {"session_seq": self.manifest["source_last_seq"],
                         "history_revision": self.manifest["source_history_revision"]}
        self.descriptor = {
            "session": self.session, "parent_session_id": None,
            "workspace_path": str(self.workspace), "local_path": str(self.display),
            "created_at_ms": self.records[0]["timestamp_ms"] if self.records else 0,
            "updated_at_ms": self.records[-1]["timestamp_ms"] if self.records else 0,
        }
        self.snapshots = {}

    def locator(self, value):
        require(value == self.session, "foreign archive locator")

    def snapshot_source(self, value):
        require(in_shape(value, {"session", "snapshot_id", "revision", "content_sha256"})
                and isinstance(value.get("snapshot_id"), str)
                and encode(value.get("revision")) == encode(self.revision)
                and value.get("content_sha256") == self.seal, "foreign archive snapshot")
        self.locator(value["session"])

    def active_snapshot(self, value):
        self.snapshot_source(value)
        require(self.snapshots.get(value["snapshot_id"]) == value, "unknown archive snapshot")

    def execute(self, params):
        require(isinstance(params, dict), "invalid archive operation")
        op = params.get("operation")
        if op == "open":
            require(in_shape(params, {"operation", "path"})
                    and params["path"] == str(self.display), "foreign archive display path")
            return {"result": "session", "descriptor": self.descriptor}
        if op in {"describe", "open_snapshot"}:
            require(in_shape(params, {"operation", "session"}), "invalid locator operation")
            self.locator(params["session"])
            if op == "describe":
                return {"result": "session", "descriptor": self.descriptor}
            require(len(self.snapshots) < 64, "archive snapshot capacity")
            snapshot = {"session": self.session, "snapshot_id": str(uuid.uuid4()),
                        "revision": self.revision, "content_sha256": self.seal}
            self.snapshots[snapshot["snapshot_id"]] = snapshot
            return {"result": "snapshot", "snapshot": snapshot}
        if op == "read_records":
            require(in_shape(params, {"operation", "snapshot", "after_seq", "limit"}),
                    "invalid paged archive request")
            snapshot = params["snapshot"]
            self.active_snapshot(snapshot)
            after, limit = params["after_seq"], params["limit"]
            require(integer(after, len(self.records)) and integer(limit, 1024) and limit > 0,
                    "invalid archive page boundaries")
            end = after
            budget = 0
            while end < min(after + limit, len(self.records)):
                size = self.sizes[end]
                if end > after and budget + size > PAGE_BUDGET:
                    break
                budget += size
                end += 1
            return {"result": "records", "page": {"snapshot": snapshot,
                    "records": self.records[after:end],
                    "next_after_seq": end if end < len(self.records) else None}}
        if op == "release_snapshot":
            require(in_shape(params, {"operation", "snapshot"}), "invalid snapshot release")
            self.active_snapshot(params["snapshot"])
            del self.snapshots[params["snapshot"]["snapshot_id"]]
            return {"result": "done"}
        if op == "compare_snapshots":
            require(in_shape(params, {"operation", "snapshot", "prefix"}), "invalid snapshot compare")
            self.active_snapshot(params["snapshot"])
            self.active_snapshot(params["prefix"])
            return {"result": "snapshot_prefix", "matches": True}
        if op in {"read_cache", "write_cache"}:
            required = {"operation", "session", "key"}
            if op == "read_cache":
                require(in_shape(params, required, {"source"}), "invalid archive cache read")
            else:
                require(in_shape(params, required | {"source", "value"}), "invalid archive cache decline")
            self.locator(params["session"])
            key = params["key"]
            require(isinstance(key, str) and 0 < len(key.encode("utf-8")) <= 256
                    and key not in {".", ".."} and "/" not in key and "\\" not in key,
                    "invalid cache key")
            if params.get("source") is not None:
                # Cache operations can mention a released handle. Nothing
                # is stored or read under it, but check its sealed origin.
                self.snapshot_source(params["source"])
            if op == "read_cache":
                return {"result": "metadata", "document": None}
            require(params["source"] is not None, "cache decline needs a source")
            return {"result": "cache_written", "etag": None}
        raise Reject("read-only archive refuses operation")


def send(frame):
    wire = encode(frame)
    require(len(wire) <= MAX_FRAME, "archive response frame byte limit")
    sys.stdout.buffer.write(wire + b"\n")
    sys.stdout.buffer.flush()


def initialize(params):
    require(in_shape(params, {"protocol_version", "component_id", "exports"}, {"_meta"})
            and params["protocol_version"] == "v3" and params["component_id"] == MODULE
            and isinstance(params["exports"], list) and len(params["exports"]) == 1,
            "wrong archive initialize binding")
    binding = params["exports"][0]
    require(in_shape(binding, set(BINDING) | {"module_config", "host_features"})
            and all(binding[k] == v for k, v in BINDING.items())
            and binding["module_config"] in (None, {})
            and isinstance(binding["host_features"], list),
            "wrong archive export")
    return {"protocol_version": "v3", "component_id": MODULE,
            "exports": [{**BINDING, "module_features": [], "config_schema": None}]}


def serve(archive):
    generation = None
    while line := sys.stdin.buffer.readline(MAX_FRAME + 1):
        require(len(line) <= MAX_FRAME and line.endswith(b"\n"), "bad archive request frame")
        req = parse_json(line)
        require(isinstance(req, dict) and req.get("jsonrpc") == "2.0", "bad JSON-RPC frame")
        if "id" not in req:
            # No outbound calls or asynchronous mutations to cancel; this
            # synchronous witness has already finished the requested read.
            require(req.get("method") == "$/cancelRequest", "unexpected JSON-RPC notification")
            continue
        request_id = req["id"]
        ident = WIRE_ID.fullmatch(request_id) if isinstance(request_id, str) else None
        require(ident is not None and all(integer(int(n)) for n in ident.groups()), "invalid archive request id")
        base = {"jsonrpc": "2.0", "id": request_id}
        try:
            require(in_shape(req, {"jsonrpc", "id", "method", "params"}), "bad JSON-RPC request")
            method, params = req["method"], req["params"]
            token, sequence = ident.groups()
            if generation is None:
                require(method == "initialize" and sequence == "0", "initialize archive first")
                answer = initialize(params)
                generation = token
            else:
                require(token == generation and sequence != "0" and method == "execute",
                        "read-only archive refuses method")
                require(in_shape(params, {"export", "lineage", "params"})
                        and params["export"] == EXPORT
                        and encode(params["lineage"]) == encode({"root_invocation_id": request_id,
                            "parent_invocation_id": None, "depth": 0}), "foreign archive invocation")
                answer = archive.execute(params["params"])
            send({**base, "result": answer})
        except Reject as e:
            send({**base, "error": {"code": -32000, "message": str(e)}})


if __name__ == "__main__":
    try:
        serve(Archive(sys.argv[1:]))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"archive fixture rejected: {exc}", file=sys.stderr)
        sys.exit(1)
