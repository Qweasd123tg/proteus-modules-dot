"""Raw-byte receipt for the offline synthetic corpus; not activation authority."""
from contextlib import contextmanager
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from uuid import UUID

HEX = re.compile(r"[0-9a-f]{64}", re.ASCII)
SLOT = re.compile(r"[0-9]{1,20}", re.ASCII)
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
MIB = 1 << 20
TOTAL_LIMIT = 64 * MIB
MAX_COUNT = 256


def require(ok, why):
    if not ok:
        raise ValueError(why)


def assert_hex(value):
    require(isinstance(value, str) and HEX.fullmatch(value) is not None, "noncanonical digest")
    return value


def strict_json(data):
    def object_pairs(pairs):
        out = {}
        for k, v in pairs:
            require(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    return json.loads(data, object_pairs_hook=object_pairs)


@contextmanager
def opened(path, flags, parent=None):
    fd = os.open(path, flags, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def fingerprint(fd, maximum, keep=False):
    initial = os.fstat(fd)
    require(stat.S_ISREG(initial.st_mode) and initial.st_nlink == 1, "bound file is not an independent regular file")
    require(initial.st_size <= maximum, "fixture exceeds proof budget")
    sha = hashlib.sha256()
    saved = bytearray() if keep else None
    prefix = b""
    total = 0
    while chunk := os.read(fd, min(64 * 1024, initial.st_size - total + 1)):
        if not prefix:
            prefix = chunk[:12]
        sha.update(chunk)
        total += len(chunk)
        require(total <= initial.st_size, "input grew during hash")
        if keep:
            saved.extend(chunk)
    final = os.fstat(fd)
    def identity(info):
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_nlink
    require(total == initial.st_size and identity(initial) == identity(final), "input changed during hash")
    return {"sha256": sha.hexdigest(), "bytes": total}, (saved if keep else prefix)


def one(parent, name, maximum, keep=False):
    require(name not in {"", ".", ".."} and "/" not in name, "not a single format-owned component")
    with opened(name, FILE, parent) as fd:
        return fingerprint(fd, maximum, keep)


def mime(prefix):
    if prefix.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if prefix.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if prefix.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if prefix.startswith(b"RIFF") and prefix[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("unsupported typed image signature")


def metadata_index_objects(data):
    value = strict_json(data)
    require(isinstance(value, dict) and set(value) == {"documents", "receipts"}, "unsupported metadata index")
    refs = set()
    def descriptor(d):
        if d is not None:
            require(isinstance(d, dict) and set(d) == {"etag", "object_sha256"}, "undefined metadata object")
            assert_hex(d["etag"])
            refs.add(assert_hex(d["object_sha256"]))
    for d in value["documents"].values():
        descriptor(d)  # Null is a tombstone. The raw envelope SHA includes it.
    for operation, entry in value["receipts"].items():
        require(str(UUID(operation)) == operation, "noncanonical metadata operation ID")
        require(isinstance(entry, dict) and set(entry) == {"request_sha256", "document"}, "undefined metadata receipt")
        assert_hex(entry["request_sha256"])
        descriptor(entry["document"])
    return refs


def inspect(source, backend, archive, pin):
    pin = assert_hex(pin)
    require(source.is_absolute() and source.resolve(strict=True) == source and SLOT.fullmatch(source.name), "expected explicit offline synthetic slot")
    require(archive.is_absolute() and archive.resolve(strict=True) == archive, "expected absolute pinned archive path")
    require(not archive.is_relative_to(source), "archive belongs outside the frozen donor")
    with opened(archive, FILE) as fd:
        evidence_file, evidence_bytes = fingerprint(fd, 16 * MIB, True)
    require(evidence_file["sha256"] == pin, "archive differs from externally supplied pin")
    data = strict_json(evidence_bytes)
    manifest = data["manifest"]
    require(data["compatibility_archive_version"] == 1 and manifest["legacy_records_included"] is True, "expected pinned compatibility archive")
    # Ordinary PR10h/10j gate validates actual typed facts in that archive.
    session_id = str(UUID(manifest["session_id"]))
    require(session_id == manifest["session_id"], "noncanonical session identity")
    total = 0
    entries = []

    def add(role, fd, name, limit, keep=False):
        nonlocal total
        require(len(entries) < MAX_COUNT, "too many fixture input objects")
        row, value = one(fd, name, min(limit, TOTAL_LIMIT - total), keep)
        total += row["bytes"]
        entries.append({"role": role, **row})
        return row, value

    with opened(source.parent, DIRECTORY) as parent, opened(source.name, DIRECTORY, parent) as slot:
        before = set(os.listdir(slot))
        j = "journal.sqlite" if backend == "sqlite" else "journal.jsonl"
        require(not ({"journal.sqlite-wal", "journal.sqlite-shm", "journal.sqlite-journal"} & before),
                "SQLite fixture is not an independently checkpointed copy")
        allowed = {j, "session.json", "images", ".storage-catalog-v1.json", ".storage-metadata.json", ".metadata-objects"}
        require(before <= allowed and {j, "session.json"} <= before, "unclassified source entry")
        _, session = add("session_descriptor_raw", slot, "session.json", MIB, True)
        descriptor = strict_json(session)
        require(descriptor["session_id"] == session_id, "different session descriptor")
        add("journal_raw", slot, j, 48 * MIB)
        # Lifecycle evidence is compared by role. This is not copied as target authority.
        control = "." + source.name + ".storage-control.json"
        add("source_control_raw", parent, control, MIB)
        refs = set()
        if ".storage-metadata.json" in before:
            _, value = add("metadata_index_raw", slot, ".storage-metadata.json", 16 * MIB, True)
            refs = metadata_index_objects(value)
        if refs or ".metadata-objects" in before:
            with opened(".metadata-objects", DIRECTORY, slot) as objects:
                require(set(os.listdir(objects)) == {h + ".json" for h in refs}, "metadata object inventory incomplete or unclassified")
                for digest in sorted(refs):
                    obj, _ = add("metadata_object", objects, digest + ".json", MIB)
                    require(obj["sha256"] == digest, "metadata object digest mismatch")
        wanted = {assert_hex(i["sha256"]): (i["bytes"], i["mime_type"]) for i in manifest["images"]}
        require(len(wanted) == len(manifest["images"]), "duplicate image descriptor")
        if wanted or "images" in before:
            with opened("images", DIRECTORY, slot) as objects:
                require(set(os.listdir(objects)) == set(wanted), "image inventory incomplete or unclassified")
                for digest in sorted(wanted):
                    obj, header = add("typed_image", objects, digest, 5 * MIB)
                    require((obj["sha256"], obj["bytes"], mime(header)) == (digest, *wanted[digest]), "image size, bytes or MIME differs")
                    entries[-1]["mime_type"] = wanted[digest][1]
        require(set(os.listdir(slot)) == before, "slot inventory changed")

    return {
        "format": "proteus-frozen-source-fixture-receipt/v1",
        "backend": backend,
        "session_id": session_id,
        "source_last_seq": manifest["source_last_seq"],
        "source_history_revision": manifest["source_history_revision"],
        "archive_sha256": pin,
        "typed_records_sha256": assert_hex(manifest["typed_records_sha256"]),
        "objects": entries,
        "explicit_test_scope": "quiescent synthetic copy; external fence and semantic verification still required",
        "authorizes_activation": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--backend", choices=("jsonl", "sqlite"), required=True)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--archive-sha256", required=True)
    a = p.parse_args()
    proof = inspect(a.source, a.backend, a.archive, a.archive_sha256)
    print(json.dumps(proof, sort_keys=True, ensure_ascii=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
