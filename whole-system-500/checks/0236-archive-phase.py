"""Local archive-phase A/B; no backend, full Portable, package signer or network."""
import argparse
import ast
import copy
import hashlib
import io
from pathlib import Path
import random
import stat
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch


def nodes_only(file, wanted):
    module = ast.parse(file.read_text(), filename=str(file))
    nodes = [statement for statement in module.body
             if isinstance(statement, (ast.FunctionDef, ast.ClassDef)) and statement.name in wanted]
    assert {node.name for node in nodes} == set(wanted)
    return nodes


def archive_phase(path, namespace):
    probe, = nodes_only(path, {"probe"})
    outer = next(s for s in probe.body if isinstance(s, ast.With)
                 and "archive.open('rb')" in ast.unparse(s.items[-1].context_expr))
    final = outer.body[-1]
    assert isinstance(final, ast.Return)
    stop = next(i for i,s in enumerate(outer.body) if isinstance(s, ast.Assign)
                and ast.unparse(s.targets[0]) == "portable")
    digest_index = next(i for i,s in enumerate(outer.body) if isinstance(s, ast.Assign)
                       and ast.unparse(s.targets[0]) == "digest")
    digest_statements = outer.body[digest_index:digest_index+1]
    if ast.unparse(outer.body[digest_index-1]) == "stream.seek(0)":
        digest_statements = [outer.body[digest_index-1], *digest_statements]
    focused = copy.deepcopy(probe)
    focused.name = "archive_phase"
    selected = copy.deepcopy(outer)
    record = ast.parse(
        "return digest, {f.relative_to(portable).as_posix(): f.read_bytes() "
        "for f in sorted(portable.rglob('*')) if f.is_file()}"
    ).body
    selected.body = copy.deepcopy(outer.body[:stop+1] + digest_statements) + record
    focused.body = [selected]
    code = ast.fix_missing_locations(ast.Module(body=[focused], type_ignores=[]))
    exec(compile(code, str(path), "exec"), namespace)
    return namespace["archive_phase"]


def one(path, data, open_archive):
    with open_archive(path) as tar:
        for name, raw in (("Proteus/share/release-sources.json", b'{"version":"1.0.0"}\n'),
                          ("Proteus/bin/inert bytes", data)):
            item = tarfile.TarInfo(name)
            item.size = len(raw)
            tar.addfile(item, io.BytesIO(raw))


def main():
    parser = argparse.ArgumentParser()
    for name in ("original", "patched", "release_archive", "patched_tests"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    import os
    baseline = dict(tarfile=tarfile, tempfile=tempfile, Path=Path, hashlib=hashlib, os=os, stat=stat)
    updated = dict(baseline)
    nodes = ast.Module(body=nodes_only(args.patched, {"_archive_stamp","_ArchiveDigest"}), type_ignores=[])
    exec(compile(nodes, str(args.patched), "exec"), updated)
    writer = {}
    exec(compile(args.release_archive.read_text(), str(args.release_archive), "exec"), writer)
    open_archive = writer["open_archive"]
    old = archive_phase(args.original, baseline)
    new = archive_phase(args.patched, updated)
    with tempfile.TemporaryDirectory(prefix="Proteus-archive-digest-AB-") as tmp:
        rng = random.Random(42)
        for size in (0, 1, 775, 16160, 1_250_003):
            path = Path(tmp) / f"ordinary-{size}.tar.gz"
            one(path, rng.randbytes(size), open_archive)
            with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as full:
                before = old(path, None)
                full.assert_called_once()
            with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as full:
                after = new(path, None)
                full.assert_not_called()
            assert before == after and before[0] == hashlib.sha256(path.read_bytes()).hexdigest()
        # Benign gzip with a long optional zero tail. If extraction didn't consume
        # every raw byte, the same exact full-descriptor checksum remains required.
        with path.open("ab") as suffix:
            suffix.write(bytes(131072))
        with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as full:
            expected = old(path,None)
            actual = new(path,None)
            assert full.call_count == 2
        assert actual == expected and actual[0] == hashlib.sha256(path.read_bytes()).hexdigest()
        invalid = Path(tmp) / "not-an-archive.tar.gz"
        invalid.write_bytes(b"ordinary file, not an archive")
        errors = []
        with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as full:
            for branch in (old,new):
                try:
                    branch(invalid,None)
                except tarfile.ReadError as err:
                    errors.append(str(err))
            full.assert_not_called()
        assert len(errors) == 2 and errors[0] == errors[1]
    # Execute the two permanent added test methods verbatim without importing
    # smoke's backend/toolchain dependency tree. Only their real stdlib helpers run.
    module = types.SimpleNamespace(_ArchiveDigest=updated["_ArchiveDigest"])
    env = dict(unittest=unittest, tempfile=tempfile, Path=Path, tarfile=tarfile,
               io=io, hashlib=hashlib, patch=patch, open_archive=open_archive,
               smoke_portable=module)
    tests = ast.Module(body=nodes_only(args.patched_tests, {"ReleaseArchiveDigestTests"}), type_ignores=[])
    exec(compile(tests, str(args.patched_tests), "exec"), env)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(env["ReleaseArchiveDigestTests"])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    assert result.testsRun == 2 and result.wasSuccessful()
    print("real extraction: five regular gzip A/B, padded fallback A/B, identical invalid format error; two exact permanent tests")


if __name__ == "__main__":
    main()
