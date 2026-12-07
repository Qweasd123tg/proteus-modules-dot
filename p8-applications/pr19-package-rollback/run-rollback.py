"""Stock exact installer rollback on an injected manifest publication error."""
from pathlib import Path
import argparse
import errno
import filecmp
import hashlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from unittest.mock import patch

TREE = "43cb54a16c1235235746fcfd50d53aa9f24cce72"
SOURCES = {
    "package.py": "9f48bd9797178af5b41927dbfe305b24ad499b43",
    "package_manifest.py": "b44c79afa52eea72c16c9cbf0caad8813e511071",
    "LICENSE": "da2bb1bb903cf1465b84521b4d164e7695c4f411",
    "tests/test_package.py": "89cc9f549794cf21c553229646f3268673066edf",
}
PACKAGE = "proteus-example-stateful-counter"
VERSION = "0.1.0"
EXPORTS = {"tool": ["example.counter"]}
ELF = Path("bin") / PACKAGE
MANIFEST = Path("share/modules") / PACKAGE / "module.json"
NOTICE = MANIFEST.parent / "licenses/NOTICE"
ORIGINAL_SHA = "ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270"
MANIFEST_SHA = "23eee76123d983878cd33f4b7860ca7ebf4b15796fb2a1a67bb698cb955a219f"
STOCK_TESTS = [
    "PackageTests.test_staging_and_each_publish_failure_preserve_entire_selected_package",
    "PackageTests.test_failed_first_install_removes_new_outputs",
    "PackageTests.test_failed_restore_retains_previous_binary_with_diagnostic",
]

def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()

def source(modules, holder):
    hashes = {}
    for rel, wanted in SOURCES.items():
        data = subprocess.check_output(["git", "-C", str(modules), "show", f"{TREE}:{rel}"])
        assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == wanted
        p = holder / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        hashes[rel] = digest(p)
    return hashes

def snapshot(root):
    inventory = {}
    for entry in sorted(root.rglob("*")):
        meta = entry.lstat()
        key = str(entry.relative_to(root))
        mode = oct(stat.S_IMODE(meta.st_mode))
        assert not entry.is_symlink()
        if stat.S_ISDIR(meta.st_mode):
            inventory[key] = {"kind": "directory", "mode": mode}
        else:
            assert stat.S_ISREG(meta.st_mode)
            inventory[key] = {"kind": "file", "mode": mode, "bytes": meta.st_size,
                              "sha256": digest(entry)}
    return inventory

def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules-repo", type=Path, required=True)
    parser.add_argument("--stage-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=here / "run")
    args = parser.parse_args()
    output = args.output.resolve()
    assert output != here and output.is_relative_to(here)
    output.mkdir(mode=0o700)
    stock = output / "stock"
    hashes = source(args.modules_repo, stock)

    # Known seed only. The pin is independent of the record and manifest.
    receipt_path = args.stage_receipt.resolve(strict=True)
    record = json.loads(receipt_path.read_bytes())
    baseline = receipt_path.parent / "installed"
    assert record["modules_tree"] == TREE
    assert Path(record["executable"]) == baseline / ELF
    assert Path(record["manifest"]) == baseline / MANIFEST
    assert digest(baseline / ELF) == ORIGINAL_SHA
    assert digest(baseline / MANIFEST) == MANIFEST_SHA
    before = snapshot(baseline)
    assert before[str(ELF)]["bytes"] == 23_624_656
    previous_manifest = json.loads((baseline / MANIFEST).read_bytes())
    assert previous_manifest == {"id": PACKAGE, "version": VERSION, "exports": EXPORTS,
                                 "command": [ELF.as_posix()], "sha256": ORIGINAL_SHA}

    env = dict(os.environ, TMPDIR=str(output))
    stock_tests = subprocess.run(
        [sys.executable, "-I", "-B", str(stock / "tests/test_package.py"), "-v", *STOCK_TESTS],
        capture_output=True, env=env, check=False,
    )
    (output / "stock-tests.log").write_bytes(stock_tests.stdout + stock_tests.stderr)
    stock_tests.check_returncode()

    spec = importlib.util.spec_from_file_location("stock_package_43cb54a", stock / "package.py")
    packager = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(packager)
    replacements = []
    with tempfile.TemporaryDirectory(prefix="private-fault-target.", dir=output) as private:
        case = Path(private)
        root = case / "runtime-copy"
        shutil.copytree(baseline, root)
        assert snapshot(root) == before

        fixture = case / "fixture"
        folder = fixture / "components/counter"
        folder.mkdir(parents=True)
        shutil.copy2(stock / "LICENSE", fixture / "LICENSE")
        bank = fixture / "dist/.artifacts"
        bank.mkdir(parents=True)
        metadata = folder / "Cargo.toml"
        metadata.write_text(
            f'[package]\nname = "{PACKAGE}"\nversion = "{VERSION}"\n'
            f'[package.metadata.proteus]\nid = "{PACKAGE}"\nimplementation = "components/counter"\n'
        )
        (folder / "exports.json").write_text(json.dumps(EXPORTS))
        (folder / "NOTICE").write_text("Synthetic notice for rollback observation.\n")
        candidate = case / "second-executable-never-run"
        shutil.copy2(baseline / ELF, candidate)
        with candidate.open("ab") as file:
            file.write(b"\nP19 rollback witness; do not execute.\n")
        updated_sha = digest(candidate)
        assert updated_sha != ORIGINAL_SHA
        (bank / "release.json").write_text(json.dumps({"packages": {PACKAGE: {
            "manifest": str(metadata), "executable": str(candidate), "binary": PACKAGE,
            "exports": EXPORTS, "version": VERSION, "sha256": updated_sha,
        }}}))

        real_replace = os.replace
        injected = OSError(errno.EIO, "P19 synthetic publication failure before manifest replace")
        faults = []
        at_fault = {}

        def replace(source_path, target_path):
            src, target = Path(source_path), Path(target_path)
            rel = str(target.relative_to(root))
            publication = ".stage-" in src.name
            restoration = ".rollback-" in src.name
            assert publication != restoration
            if target == root / MANIFEST and publication:
                assert not faults
                # Do not assume the old set survived: prove new binary+notice are
                # already visible under the unchanged old manifest before error.
                assert digest(root / ELF) == updated_sha
                assert (root / NOTICE).is_file()
                assert digest(root / MANIFEST) == MANIFEST_SHA
                assert json.loads(src.read_bytes()) == dict(previous_manifest, sha256=updated_sha)
                at_fault.update(previous_manifest_sha256=MANIFEST_SHA,
                                visible_candidate_sha256=updated_sha,
                                new_notice_visible=True)
                faults.append(rel)
                raise injected
            result = real_replace(source_path, target_path)
            replacements.append({"path": rel, "phase": "publish" if publication else "restore"})
            return result

        try:
            with patch.object(packager.os, "replace", side_effect=replace):
                packager.main(
                    ["--no-build", "--package", PACKAGE, "--install", str(root)], root=fixture
                )
        except OSError as caught:
            assert caught is injected and caught.errno == errno.EIO
            assert not getattr(caught, "__notes__", []), "rollback was incomplete"
        else:
            raise AssertionError("the failure was unexpectedly swallowed")
        assert faults == [str(MANIFEST)]
        after = snapshot(root)
        assert before == after, (before, after)
        assert snapshot(baseline) == before
        for path, item in after.items():
            if item["kind"] == "file":
                assert filecmp.cmp(baseline / path, root / path, shallow=False)
        assert not (root / NOTICE).exists()
        assert not any(".stage-" in part or ".rollback-" in part for part in after)

    result = {
        "modules_tree": TREE, "exact_source_sha256": hashes, "stock_tests_passed": len(STOCK_TESTS),
        "stage_receipt_sha256": digest(receipt_path), "package_version": VERSION,
        "candidate_executed": False, "publish_error": {"errno": errno.EIO, "paths": faults},
        "at_fault": at_fault, "observed_replaces": replacements, "installed_inventory": after,
        "equal_visible_paths_bytes_modes": True, "no_partial_extra_files": True,
        "source_stage_unchanged": True,
    }
    (output / "rollback-receipt.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
