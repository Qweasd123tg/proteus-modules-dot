#!/usr/bin/env python3
"""Stage a locally linked old-SDK fixture through exact ordinary Modules package.py."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MODULES = "43cb54a16c1235235746fcfd50d53aa9f24cce72"
ID = "proteus-example-stateful-counter"
VERSION = "0.1.0"
EXPORTS = {"tool": ["example.counter"]}
PINS = {
    "package.py": "6aeca612cb8c89b09eccd4efba00bcd008fe4eb7bc0c41fb74d71a54d5deee0c",
    "package_manifest.py": "8dc9173893a8a5a52717b47026c51a0458782171945af7fe13f3e547cc85fc54",
    "LICENSE": "92b63b9b63eb11552591c4aeea9643c177929bb2b41faf8905dffe78cff6ac96",
}

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("modules-source", "old-native", "old-build", "author-manifest", "out"):
        cli.add_argument("--" + arg, required=True, type=lambda p: Path(p).resolve(strict=True))
    a = cli.parse_args()
    native = json.loads(a.old_build.read_text())
    sha_old = sha(a.old_native)
    if (native["sdk_core"] != "63f8571997f0b1525826fe1223a58b457f1d8218"
            or sha_old != native["binary_sha256"]
            or sha(a.author_manifest) != "2fd068bdceb4f5dfec679fa57330c3b8116dc314f3c0e83acef32da26a3e1ce1"):
        raise RuntimeError("unexpected linked ELF or author metadata")
    stage = a.out / "installed-old"
    if stage.exists():
        raise RuntimeError("use an output directory without installed-old")
    with tempfile.TemporaryDirectory(prefix="installer-", dir=a.out) as tmp:
        root = Path(tmp)
        for name, pin in PINS.items():
            data = subprocess.check_output(["git", "-C", str(a.modules_source), "show", f"{MODULES}:{name}"])
            if hashlib.sha256(data).hexdigest() != pin:
                raise RuntimeError(f"unexpected installed packager input: {name}")
            (root / name).write_bytes(data)
        project = root / "components/counter"
        project.mkdir(parents=True)
        author = project / "Cargo.toml"
        author.write_bytes(a.author_manifest.read_bytes() + (
            f'\n[package.metadata.proteus]\nid = "{ID}"\nimplementation = "components/counter"\n'
        ).encode())
        (project / "exports.json").write_text(json.dumps(EXPORTS) + "\n")
        index = root / "dist/.artifacts/release.json"
        index.parent.mkdir(parents=True)
        index.write_text(json.dumps({"packages": {ID: {
            "manifest": str(author), "executable": str(a.old_native), "binary": ID,
            "exports": EXPORTS, "version": VERSION, "sha256": sha_old,
        }}}))
        subprocess.run([sys.executable, "-B", str(root / "package.py"), "--no-build",
                        "--package", ID, "--install", str(stage)], cwd=root, check=True,
                       env={"PATH": os.defpath, "HOME": tmp, "TMPDIR": tmp},
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=20)
    manifest = stage / "share/modules" / ID / "module.json"
    binary = stage / "bin" / ID
    if sha(binary) != sha_old or json.loads(manifest.read_text()) != {
            "id": ID, "version": VERSION, "command": [f"bin/{ID}"], "exports": EXPORTS, "sha256": sha_old,
    }:
        raise RuntimeError("unexpected native package output")
    print(json.dumps({"modules_packager_tree": MODULES, "package_id": ID, "version": VERSION,
                      "sdk_core": native["sdk_core"], "executable_sha256": sha_old,
                      "manifest_sha256": sha(manifest), "packager_inputs_sha256": PINS}, indent=2))

if __name__ == "__main__":
    main()
