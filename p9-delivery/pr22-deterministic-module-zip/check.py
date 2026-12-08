"""Check whether standalone Echo ZIPs are reproducible; never run the executable."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

BASE = "ecb475ea49769dac060123b209f2fa4f4916dc21"
PATCH = "015f66e28ce0745763e8871c1f6fbccc4dd8a8628a85db0cccfff07fc80d07d0"
ECHO = "fa4641c99e3ee9532d8724663343a6dfa4ad44e6d364178e651efc8926683fcc"
NAME = "proteus-rust-tool-example"
VERSION = "0.1.0-alpha.2"
EXPORTS = {"tool": ["example.echo"]}
EXE = f"bin/{NAME}"
MODULE = f"share/modules/{NAME}"

def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()

def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], timeout=15)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("modules", "patch", "echo", "provenance", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    a = parser.parse_args()
    output = a.output.absolute()
    assert digest(a.echo) == ECHO and digest(a.patch) == PATCH
    output.mkdir(mode=0o700)
    results = {}
    for variant in ("original", "candidate"):
        for ordinal, (zone, seconds) in enumerate((("UTC0", 1_000_000_000), ("EST5", 1_200_000_000))):
            key = f"{variant}-{ordinal}"
            root = output / key
            root.mkdir()
            for name in ("package.py", "package_manifest.py", "LICENSE"):
                (root / name).write_bytes(git(a.modules, "show", f"{BASE}:{name}"))
            if variant == "candidate":
                git(root, "apply", "--include=package.py", str(a.patch.resolve()))
            component = root / "components/echo"
            component.mkdir(parents=True)
            manifest = component / "Cargo.toml"
            manifest.write_text(f'[package]\nname = "{NAME}"\nversion = "{VERSION}"\nedition = "2024"\n\n[package.metadata.proteus]\nid = "{NAME}"\nimplementation = "components/echo"\n', encoding="utf-8")
            (component / "PROVENANCE.md").write_bytes(a.provenance.read_bytes())
            (component / "exports.json").write_text(json.dumps(EXPORTS), encoding="utf-8")
            binary = root / NAME
            shutil.copyfile(a.echo, binary)
            binary.chmod(0o700)
            os.utime(binary, (seconds, seconds))
            index = root / "dist/.artifacts/dev.json"
            index.parent.mkdir(parents=True)
            index.write_text(json.dumps({"packages": {NAME: {
                "manifest": str(manifest), "executable": str(binary), "binary": NAME,
                "exports": EXPORTS, "version": VERSION, "sha256": ECHO}}}), encoding="utf-8")
            env = dict.fromkeys(("HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"), str(root))
            env.update(TZ=zone, LC_ALL="C.UTF-8", PATH="/usr/bin:/bin", CARGO_NET_OFFLINE="true")
            subprocess.run([sys.executable, "-IB", "package.py", "--no-build", "--profile",
                            "dev", "--package", NAME, "--output", "archives"],
                           cwd=root, env=env, timeout=30, check=True, capture_output=True)
            archive, = (root / "archives").glob("*.zip")
            with zipfile.ZipFile(archive) as z:
                expected = {EXE, f"{MODULE}/module.json", f"{MODULE}/licenses/PROVENANCE.md", f"{MODULE}/licenses/LICENSE"}
                assert len(z.namelist()) == len(expected) and set(z.namelist()) == expected
                with z.open(EXE) as entry:
                    assert hashlib.file_digest(entry, "sha256").hexdigest() == ECHO
                assert json.loads(z.read(f"{MODULE}/module.json")) == {
                    "id": NAME, "version": VERSION, "command": [EXE], "exports": EXPORTS, "sha256": ECHO}
                assert z.read(f"{MODULE}/licenses/PROVENANCE.md") == a.provenance.read_bytes()
                assert z.read(f"{MODULE}/licenses/LICENSE") == (root / "LICENSE").read_bytes()
                mode = z.getinfo(EXE).external_attr >> 16
                assert stat.S_ISREG(mode) and mode & stat.S_IXUSR
                dates = sorted({entry.date_time for entry in z.infolist()})
                payloads = {}
                for name in sorted(expected):
                    with z.open(name) as entry:
                        payloads[name] = hashlib.file_digest(entry, "sha256").hexdigest()
            assert binary.stat().st_mtime == seconds and digest(binary) == ECHO
            results[key] = {"tz": zone, "source_mtime": seconds, "zip_sha256": digest(archive),
                            "zip_bytes": archive.stat().st_size, "dates": dates,
                            "files": payloads, "executable_mode": oct(mode)}
    assert len({json.dumps(row["files"], sort_keys=True) for row in results.values()}) == 1
    assert len({row["executable_mode"] for row in results.values()}) == 1
    assert results["original-0"]["zip_sha256"] != results["original-1"]["zip_sha256"]
    assert results["candidate-0"]["zip_sha256"] == results["candidate-1"]["zip_sha256"]
    assert results["candidate-0"]["dates"] == [(2000, 1, 2, 12, 0, 0)]
    print(json.dumps({"modules": BASE, "patch_sha256": PATCH, "echo_sha256": ECHO,
                      "executed_worker": False, "installed": False, "cases": results},
                     indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
