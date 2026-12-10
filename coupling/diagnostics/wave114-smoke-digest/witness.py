"""Count staging work on malformed smoke receipts with inert local files."""
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def load(version):
    scripts = Path(version).resolve() / "scripts"
    spec = importlib.util.spec_from_file_location(version, scripts / "release.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(scripts))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def run(version):
    release = load(version)
    with TemporaryDirectory() as temporary:
        build = Path(temporary)
        share = build / "Proteus/share"
        share.mkdir(parents=True)
        record = {"version": "0.1.0", "sources": {"Proteus-desktop": {"dirty": False}}}
        (share / "release-sources.json").write_text(json.dumps(record))
        binary = build / f"Proteus-0.1.0-linux-{os.uname().machine}.tar.gz"
        binary.write_bytes(b"inert fixture")
        smoke = build / "verification/release-smoke.json"
        smoke.parent.mkdir()
        previous = build / "release/SHA256SUMS"
        previous.parent.mkdir()
        previous.write_bytes(b"previous")
        report = {"status": "passed", "source_manifest": record, "elf_build_ids": {"bin/proteus": "a1b2"}}
        with (patch.object(release, "BUILD", build),
              patch.object(release, "check_sources", return_value=dict.fromkeys(("harness", "modules", "extensions"))),
              patch.object(release, "manifest", return_value=record),
              patch.object(release, "release_symbol_files", return_value=[]) as symbols,
              patch.object(release.shutil, "copy2", wraps=release.shutil.copy2) as copy,
              patch.object(release.hashlib, "file_digest", wraps=release.hashlib.file_digest) as digest,
              patch.object(release, "source_archive", side_effect=AssertionError("unexpected source export"))):
            errors = []
            for value in (None, 12, ["a" * 64], "a" * 63, "A" * 64, " " + "a" * 64, "G" * 64):
                smoke.write_text(json.dumps(report if value is None else {**report, "archive_sha256": value}))
                try:
                    release.assets()
                except SystemExit as error:
                    errors.append(str(error))
            assert len(errors) == 7
            assert previous.read_bytes() == b"previous" and binary.read_bytes() == b"inert fixture"
            counts = (symbols.call_count, copy.call_count, digest.call_count)
            print(version, "refusals", len(errors), "symbol_lookups / archive_copies / archive_hashes", counts)
            return counts


assert run("clean") == (7, 7, 7)
assert run("tree") == (0, 0, 0)
