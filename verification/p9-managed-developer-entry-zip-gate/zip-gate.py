#!/usr/bin/env python3
"""Fixture/smoke for a separately built, hash-pinned Proteus Native binary."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
import zipfile

ID = "zip-smoke"
MARK = ".proteus-managed-ui-v1"
GEN = ".proteus-ui-generation-"
RECEIPT = ".receipt-v1.json"
REVISION = "f6edc7231940092f83b4f99b05ed24acb20cf3d2"
PATCH = "ccfce76c0cb42e1da8451b88a9ac65f1edc75cb9fff51a5c0162fc730f7a0d22"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fixture(title):
    manifest = {
        "protocol": 4, "id": ID, "title": title, "command": ["./run"],
        "dependencies": {"core": False},
        "required_features": ["manifest.dependencies.core.v1"],
        "surfaces": {"page": {}},
    }
    return {
        "extension.json": (json.dumps(manifest, sort_keys=True).encode(), 0o644),
        "run": (b"fixture only: this string must never be executed\n", 0o755),
        "payload/data.txt": ((title + "\n").encode() * 16, 0o640),
    }


def stage_rejection_fixture():
    files = fixture("Incomplete staged update")
    manifest = json.loads(files["extension.json"][0])
    manifest["required_features"].append("manifest.agent_instructions.v1")
    manifest["agent_instructions"] = [{"skill": "guide", "path": "skills/guide"}]
    files["extension.json"] = (json.dumps(manifest, sort_keys=True).encode(), 0o644)
    # Give load() a materialized directory but omit the required SKILL.md.
    files["skills/guide/README.md"] = (b"Fixture marker only.\n", 0o644)
    return files


def write_zip(path, contents, method):
    with zipfile.ZipFile(path, "x") as z:
        for name, (raw, mode) in contents.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | mode) << 16
            z.writestr(info, raw, compress_type=method)


def write_catalog(place, contents):
    place.mkdir()
    package = place / "entry"
    for name, (raw, mode) in contents.items():
        file = package / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(raw)
        file.chmod(mode)
    index = {
        "format": 1, "title": "Smoke",
        "categories": [{"id": "ui", "title": "UI"}],
        "entries": [{"id": ID, "kind": "client_extension", "title": "Smoke",
                     "version": "v2", "category": "ui", "path": "entry"}],
    }
    (place / "proteus-catalog.json").write_text(json.dumps(index), encoding="utf-8")


def verify_fixture(path, contents, method):
    """Verify input construction only; this is not a Rust decoder test."""
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, "fixture CRC rejected by Python")
        require(set(z.namelist()) == set(contents), "unexpected fixture names")
        for info in z.infolist():
            raw, mode = contents[info.filename]
            require(info.compress_type == method, "wrong fixture compression")
            require((info.external_attr >> 16) == (stat.S_IFREG | mode), "wrong fixture mode")
            require(z.read(info) == raw, "wrong fixture payload")


def package_snapshot(package, contents):
    names = {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()}
    require(names == set(contents), f"wrong package files: {names}")
    actual = {}
    for name, (raw, source_mode) in contents.items():
        file = package / name
        expected_mode = (source_mode & 0o755) | 0o600  # exact Contents::install_checked mask
        actual[name] = (file.read_bytes(), stat.S_IMODE(file.stat().st_mode))
        require(actual[name] == (raw, expected_mode), f"wrong bytes/mode: {name}")
    return actual


def gate(binary, pinned_hash, parent):
    require(binary.is_file() and os.access(binary, os.X_OK), "expected executable")
    require(binary.open("rb").read(4) == b"\x7fELF", "expected Linux ELF")
    require(re.fullmatch(r"[a-f0-9]{64}", pinned_hash), "expected lowercase sha256")
    require(sha(binary) == pinned_hash, "binary differs from build receipt")
    work = parent / "run"
    work.mkdir()
    xdg = {k: str(parent / k) for k in (
        "HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
        "XDG_CACHE_HOME", "XDG_RUNTIME_DIR", "PROTEUS_HOME")}
    for path in xdg.values():
        Path(path).mkdir(mode=0o700)
    environment = {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", **xdg}
    checks = []

    def cli(ok, *args):
        p = subprocess.run([str(binary), "--managed-ui-dev", *map(str, args)],
                           cwd=work, env=environment, text=True, capture_output=True, timeout=10)
        require(p.returncode == (0 if ok else 2),
                f"{args[0]} exited {p.returncode}, stderr={p.stderr[:600]!r}")
        if not ok:
            require(not p.stdout, f"rejected {args[0]} printed a success token")
        checks.append(args[0] if ok else f"{args[0]}_rejected")
        return p.stdout.strip(), p.stderr

    root = Path(cli(True, "init", work)[0])
    require(root.parent == work and (root / MARK).is_file(), "not a fresh developer root")
    require(cli(True, "status", root, ID)[0] == "new", "slot was occupied")

    def publication(tok, route, contents):
        require(re.fullmatch(r"\.proteus-ui-generation-[a-f0-9-]{36}", tok), "bad token")
        target = Path(tok) / ID
        record = json.loads((root / tok / RECEIPT).read_bytes())
        require(record["id"] == ID and record["generation"] == str(target), "wrong persistent receipt")
        require(record["owner"]["route"] == route, "wrong route receipt")
        require((root / tok / ".lease").is_file(), "no host lease file")
        return package_snapshot(root / target, contents)

    a = cli(True, "archive", root, ID, "new", parent / "stored.zip")[0]
    require((root / ID).readlink() == Path(a) / ID, "wrong first selection")
    publication(a, "archive", fixture("Stored"))
    b = cli(True, "archive", root, ID, a, parent / "deflated.zip")[0]
    require(a != b and cli(True, "status", root, ID)[0] == b, "wrong updated selection")
    expected_package = publication(b, "archive", fixture("Deflated"))
    publication(a, "archive", fixture("Stored"))

    before = (root / b / RECEIPT).read_bytes()

    def root_snapshot():
        out = {}
        for path in sorted(root.rglob("*")):
            name = path.relative_to(root).as_posix()
            if path.is_symlink():
                out[name] = ("symlink", str(path.readlink()))
            elif path.is_dir():
                out[name] = ("dir", stat.S_IMODE(path.stat().st_mode))
            elif path.is_file():
                out[name] = ("file", stat.S_IMODE(path.stat().st_mode), sha(path))
            else:
                raise RuntimeError(f"unexpected object inside developer root: {name}")
        return out

    before_tree = root_snapshot()
    generations = sorted(p.name for p in root.iterdir() if p.name.startswith(GEN))
    _, error = cli(False, "archive", root, ID, b, parent / "not-zip.zip")
    require("ZIP" in error, "not rejected by archive decoder")
    _, error = cli(False, "archive", root, ID, b, parent / "no-manifest.zip")
    require("extension.json" in error, "not rejected at package admission")
    _, error = cli(False, "archive", root, ID, b, parent / "missing-skill.zip")
    require("cannot resolve SKILL.md" in error,
            "not rejected by manifest::load after staging files")
    require(cli(True, "status", root, ID)[0] == b and (root / b / RECEIPT).read_bytes() == before,
            "failed input changed active generation or receipt")
    require(sorted(p.name for p in root.iterdir() if p.name.startswith(GEN)) == generations,
            "rejected package unexpectedly created published generation")
    require(root_snapshot() == before_tree,
            "rejected staged update changed old bytes/receipt or left a temporary entry")

    cli(True, "remove", root, ID, b)
    require(cli(True, "status", root, ID)[0] == "new", "slot not withdrawn")
    require(publication(b, "archive", fixture("Deflated")) == expected_package, "old bytes lost")
    c = cli(True, "catalog", root, ID, "new", parent / "checkout")[0]
    require(c not in (a, b) and cli(True, "status", root, ID)[0] == c, "catalog did not publish")
    require(publication(c, "catalog", fixture("Deflated")) == expected_package,
            "same package ZIP and catalog differ")
    require(all(not any(Path(path).iterdir()) for path in xdg.values()), "private profile was touched")
    return dict(status="passed", tested_binary_sha256=pinned_hash,
                desktop_base_expected=REVISION, c2200_patch_expected=PATCH,
                command_results=checks, entries_checked=3, actual_cli=True,
                zip_stored=True, zip_deflated=True, catalog_mode_and_byte_parity=True,
                retained_previous_generation=True, staged_failure_rollback=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--tmp-parent", type=Path, required=True)
    parser.add_argument("--fixture-only", action="store_true")
    args = parser.parse_args()
    if not args.fixture_only and not (args.binary and args.sha256):
        parser.error("pass the ELF and its SHA-256 from a verified build receipt")
    if args.fixture_only and (args.binary or args.sha256):
        parser.error("fixture-only mode does not execute a Desktop binary")
    with tempfile.TemporaryDirectory(prefix="proteus-p9-zip-gate-", dir=args.tmp_parent.resolve()) as temp:
        parent = Path(temp)
        for name, title, method in (
            ("stored.zip", "Stored", zipfile.ZIP_STORED),
            ("deflated.zip", "Deflated", zipfile.ZIP_DEFLATED),
        ):
            path = parent / name
            write_zip(path, fixture(title), method)
            verify_fixture(path, fixture(title), method)
        (parent / "not-zip.zip").write_bytes(b"Plain text, not a ZIP archive.")
        write_zip(parent / "no-manifest.zip", {"README": (b"text", 0o644)}, zipfile.ZIP_STORED)
        staged = stage_rejection_fixture()
        assert "skills/guide/SKILL.md" not in staged
        write_zip(parent / "missing-skill.zip", staged, zipfile.ZIP_DEFLATED)
        verify_fixture(parent / "missing-skill.zip", staged, zipfile.ZIP_DEFLATED)
        write_catalog(parent / "checkout", fixture("Deflated"))
        if args.fixture_only:
            report = dict(status="fixture_inputs_only", zip_tested_by_proteus=False,
                          stored_inputs=True, deflated_inputs=True, catalog_input=True,
                          staged_rejection_input=True)
        else:
            report = gate(args.binary.resolve(strict=True), args.sha256, parent)
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
