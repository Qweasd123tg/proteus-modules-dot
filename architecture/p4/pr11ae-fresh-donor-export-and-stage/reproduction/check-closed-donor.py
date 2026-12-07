#!/usr/bin/env python3
"""Fingerprint a closed, isolated native donor, without exporting any profile data."""
import argparse
import fcntl
import hashlib
import json
import os
import stat
from pathlib import Path


def file_entry(path, label):
    mode = path.lstat().st_mode
    if not stat.S_ISREG(mode):
        raise ValueError(f"{label} is not a regular file")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
        return {"role": label, "bytes": os.fstat(file.fileno()).st_size, "sha256": digest}


def fingerprint(donor):
    if donor != donor.resolve() or donor.stat().st_mode & 0o077:
        raise ValueError("expected an absolute, private, canonical synthetic directory")
    resume = json.loads((donor / "resume-receipt.json").read_bytes())
    if (resume["type"], resume["format"], resume["rows"], resume["model_requests"]) != (
        "ordinary-synthetic-resume-v1", "jsonl", 2, 0
    ):
        raise ValueError("unexpected native fixture")
    slot = donor / resume["slot"]
    journal = donor / resume["journal"]
    if not slot.is_relative_to(donor) or slot == donor or slot.resolve() != slot:
        raise ValueError("not a synthetic slot")
    if journal != slot / "journal.jsonl":
        raise ValueError("unexpected journal location")
    lock = slot.parent / f".{slot.name}.write.lock"
    if not stat.S_ISREG(lock.lstat().st_mode):
        raise ValueError("unexpected lock type")
    # A descriptor opened read-only, without creation or truncation; no new lease.
    with lock.open("rb") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        files = [
            file_entry(slot / "session.json", "metadata"),
            file_entry(journal, "journal"),
            file_entry(slot.parent / f".{slot.name}.storage-control.json", "control"),
        ]
        metadata = json.loads((slot / "session.json").read_bytes())
        if metadata["session_id"] != resume["session"]["session_id"]:
            raise ValueError("source metadata does not identify captured session")
        if Path(metadata["workspace_path"]) != donor / "workspace":
            raise ValueError("source metadata outside synthetic workspace")
    return {
        "format": "pr11ae-closed-synthetic-inventory-v1",
        "ordinary_resume_sha256": resume["storage_value_etag"],
        "canonical_history_sha256": resume["history_etag"],
        "revision": resume["revision"], "history_messages": resume["rows"], "files": files,
        "writer_lock_observed_free": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(fingerprint(args.directory), sort_keys=True, indent=2))
