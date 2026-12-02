"""Point a fresh qualification checkout at the exact local Core, not release pins."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib

CORE_TREE = "441b9e3f3ae926cc5d2028a3fdda51bad683e2cf"
MODULES_TREE = "a63bdb8c2292d5c711036353b48014efa1504f9d"
PIN = "aa530c9a0aa18597264f061b20af540d2f09995d"
URL = "https://github.com/Proteus-harness/Proteus-core.git"
NAMES = {"proteus-" + n for n in (
    "core", "contracts", "session-semantics", "module-protocol", "module-sdk", "process-host",
)}

def verify_repo(root: Path, tree: str) -> None:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    if git("rev-parse", "HEAD^{tree}") != tree or git("status", "--porcelain"):
        raise SystemExit(f"Expected a clean tree {tree}: {root}")

def prepare(core: Path, modules: Path) -> None:
    verify_repo(core, CORE_TREE)
    verify_repo(modules, MODULES_TREE)
    manifest = modules / "Cargo.toml"
    lock = modules / "Cargo.lock"
    old_manifest, old_lock = manifest.read_text(), lock.read_text()
    text = old_manifest
    for name in sorted(NAMES):
        root = core / "crates" / name
        if not (root / "Cargo.toml").is_file():
            raise SystemExit(f"Core crate missing: {root}")
        line = name + ' = { git = "' + URL + '", rev = "' + PIN + '"'
        if text.count(line) != 1:
            raise SystemExit(f"Unexpected dependency pin for {name}")
        text = text.replace(line, name + " = { path = " + json.dumps(str(root), ensure_ascii=False))
    source = f"git+{URL}?rev={PIN}#{PIN}"
    packages = tomllib.loads(old_lock)["package"]
    if {p["name"] for p in packages if p.get("source") == source} != NAMES:
        raise SystemExit("Unexpected set of locked packages for original pin")
    drop = f'source = "{source}"\n'
    if old_lock.count(drop) != len(NAMES):
        raise SystemExit("Ambiguous lock replacement")
    new_lock = old_lock.replace(drop, "")
    tomllib.loads(text)
    tomllib.loads(new_lock)
    manifest.write_text(text)
    lock.write_text(new_lock)

def verify_metadata(core: Path, metadata: Path) -> None:
    packages = json.loads(metadata.read_text())["packages"]
    for name in sorted(NAMES):
        matches = [p for p in packages if p["name"] == name]
        expected = core / "crates" / name / "Cargo.toml"
        if (len(matches) != 1 or matches[0]["source"] is not None
                or Path(matches[0]["manifest_path"]).resolve() != expected):
            raise SystemExit(f"Unexpected resolved source for {name}")
    print("Verified six local Core packages; no fallback to the older git revision.")

if __name__ == "__main__":
    operation, core, argument = sys.argv[1:]
    fn = {"prepare": prepare, "verify-metadata": verify_metadata}[operation]
    fn(Path(core).resolve(), Path(argument).resolve())
