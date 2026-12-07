"""Reproducible stock installer witness over one already checked synthetic ELF."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile

MODULES_TREE = "43cb54a16c1235235746fcfd50d53aa9f24cce72"
SOURCE_PINS = {
    "package.py": "9f48bd9797178af5b41927dbfe305b24ad499b43",
    "package_manifest.py": "b44c79afa52eea72c16c9cbf0caad8813e511071",
    "LICENSE": "da2bb1bb903cf1465b84521b4d164e7695c4f411",
}
PACKAGE = "proteus-example-stateful-counter"
VERSION = "0.1.0"
EXPORTS = {"tool": ["example.counter"]}
EXPORT = {"slot": "tool", "module_id": "example.counter", "contract_version": "v7"}
BUILD_SHA = "ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270"
BUILD_SIZE = 23624656
MANIFEST_REL = Path("share/modules") / PACKAGE / "module.json"
ELF_REL = Path("bin") / PACKAGE

def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def exact_source(modules_repo, fixture):
    for name, blob in SOURCE_PINS.items():
        data = subprocess.check_output(
            ["git", "-C", str(modules_repo), "show", f"{MODULES_TREE}:{name}"]
        )
        assert git_blob(data) == blob, f"unexpected Modules source blob: {name}"
        (fixture / name).write_bytes(data)

def make_fixture(fixture, counter, build_receipt):
    receipt = json.loads(build_receipt.read_bytes())
    assert receipt["binary_sha256"]["counter"] == BUILD_SHA, "wrong original build receipt"
    assert counter.stat().st_size == BUILD_SIZE and digest(counter) == BUILD_SHA, "wrong counter ELF"
    with counter.open("rb") as file:
        assert file.read(4) == b"\x7fELF"
    externally_pinned = receipt["source_sha256"]["Cargo.toml"]
    source_manifest = build_receipt.with_name("Cargo.toml")
    assert digest(source_manifest) == externally_pinned

    catalog = fixture / "components/counter"
    catalog.mkdir(parents=True)
    # Local metadata only: do not add the external P5 example to the stock workspace.
    manifest = catalog / "Cargo.toml"
    manifest.write_bytes(source_manifest.read_bytes() + (
        f'\n[package.metadata.proteus]\nid = "{PACKAGE}"\n'
        'implementation = "components/counter"\n'
    ).encode())
    (catalog / "exports.json").write_text(json.dumps(EXPORTS) + "\n")

    # Existing CLI consumes a build-artifact index. Seed only one verified record;
    # unlike the installed manifest, the upstream pinned SHA is independent here.
    index = fixture / "dist/.artifacts/release.json"
    index.parent.mkdir(parents=True)
    index.write_text(json.dumps({"packages": {PACKAGE: {
        "manifest": str(manifest), "executable": str(counter), "binary": PACKAGE,
        "exports": EXPORTS, "version": VERSION, "sha256": BUILD_SHA,
    }}}) + "\n")

def read_unique_json(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate manifest field")
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=unique)

class AdmissionDenied(Exception):
    """This is only the verifier predicate for the fixture, not a Core grant."""

def inspect_install(root):
    # Compare untrusted manifest data literally; never execute its command field.
    root = root.resolve(strict=True)
    manifest, executable = root / MANIFEST_REL, root / ELF_REL
    for path in [manifest, executable]:
        if path.resolve(strict=True) != path or not stat.S_ISREG(path.lstat().st_mode):
            raise AdmissionDenied("not the fixed regular staged path")
    expected = {
        "id": PACKAGE, "version": VERSION, "command": [ELF_REL.as_posix()],
        "exports": EXPORTS, "sha256": BUILD_SHA,
    }
    if read_unique_json(manifest) != expected:
        raise AdmissionDenied("manifest differs from independent package pin")
    if digest(executable) != BUILD_SHA:
        raise AdmissionDenied("installed executable digest differs from independent build pin")
    if executable.stat().st_size != BUILD_SIZE or not executable.stat().st_mode & 0o100:
        raise AdmissionDenied("installed executable metadata differs from build pin")
    return manifest, executable

def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules-repo", type=Path, required=True)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--build-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=here / "run")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(here) or output == here:
        raise SystemExit("output must be a new subdirectory beside this driver")
    output.mkdir(mode=0o700)
    fixture = output / "installer"
    fixture.mkdir()
    exact_source(args.modules_repo, fixture)
    make_fixture(fixture, args.elf.resolve(strict=True), args.build_receipt.resolve(strict=True))
    staging = output / "installed"
    staging.mkdir(mode=0o700)
    command = [
        sys.executable, "-I", "-B", str(fixture / "package.py"), "--no-build",
        "--package", PACKAGE, "--install", str(staging),
    ]
    recorded = subprocess.run(command, capture_output=True, check=False)
    (output / "install.log").write_bytes(recorded.stdout + recorded.stderr)
    recorded.check_returncode()

    manifest, executable = inspect_install(staging)
    with tempfile.TemporaryDirectory(prefix="tamper-not-executed.", dir=output) as temporary:
        altered = Path(temporary)
        (altered / MANIFEST_REL).parent.mkdir(parents=True)
        (altered / ELF_REL).parent.mkdir()
        shutil.copy2(manifest, altered / MANIFEST_REL)
        shutil.copy2(executable, altered / ELF_REL)
        # Change a byte of file content without changing metadata claims; never run it.
        with (altered / ELF_REL).open("r+b") as file:
            file.seek(-1, os.SEEK_END)
            byte = file.read(1)
            file.seek(-1, os.SEEK_END)
            file.write(bytes([byte[0] ^ 1]))
        assert (altered / MANIFEST_REL).read_bytes() == manifest.read_bytes()
        assert (altered / ELF_REL).stat().st_size == BUILD_SIZE
        try:
            inspect_install(altered)
        except AdmissionDenied as error:
            assert str(error) == "installed executable digest differs from independent build pin"
            negative = {
                "reason": str(error), "executed": False,
                "executable_sha256": digest(altered / ELF_REL),
                "manifest_sha256": digest(altered / MANIFEST_REL),
            }
        else:
            raise AssertionError("modified artifact admitted with an unchanged manifest")

    good = {
        "schema": 1, "modules_tree": MODULES_TREE,
        "source_sha256": {name: digest(fixture / name) for name in SOURCE_PINS},
        "package_id": PACKAGE, "version": VERSION, "export": EXPORT,
        "executable": str(executable), "manifest": str(manifest),
        "manifest_sha256": digest(manifest), "executable_sha256": digest(executable),
        "executable_size": executable.stat().st_size, "negative": negative,
    }
    (output / "staged-receipt.json").write_text(json.dumps(good, indent=2) + "\n")
    print(json.dumps(good, indent=2))

if __name__ == "__main__":
    main()
