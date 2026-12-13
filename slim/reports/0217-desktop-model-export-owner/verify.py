"""Prepare the exact headless Desktop settings slice and optionally run its tests.

Default is source-only. For --native, provide matching prebuilt rlibs in --deps,
or pass exact --contracts, --serde, --serde-json paths if multiple are present.
No Cargo rebuild, GPUI, profile files or network.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
META = json.loads((HERE / "source.json").read_text())
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
for key in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_OBJECT_DIRECTORY"):
    ENV.pop(key, None)
CAT = "src/settings/catalog.rs"
OLD = "19d44da359ef4827deb4bca2c02649a86b19e731"


def run(*args, cwd, data=None):
    return subprocess.run(args, input=data, cwd=cwd, stdout=subprocess.PIPE,
                          env=ENV, check=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--source-overlay", type=Path,
                        help="Local-only: reconstruct the two changed inputs from 19d44da3. All 20 blob IDs are checked.")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--rustc", default="rustc")
    parser.add_argument("--deps", type=Path)
    parser.add_argument("--contracts", type=Path)
    parser.add_argument("--serde", type=Path)
    parser.add_argument("--serde-json", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if args.native and not args.deps:
        parser.error("--native requires --deps")
    patch = args.patch.read_bytes()
    assert hashlib.sha256(patch).hexdigest() == META["candidate_sha256"]
    pin = OLD if args.source_overlay else META["desktop"]
    with tempfile.TemporaryDirectory(prefix="desktop-model-badge-") as tmp:
        root = Path(tmp).resolve()
        ENV["TMPDIR"] = str(root)
        def git(*cmd, data=None):
            return run("git", *cmd, cwd=root, data=data)
        git("init", "--quiet")
        for path in META["src_blobs"]:
            target = root / path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(run("git", "show", pin + ":" + path, cwd=args.desktop))
        if args.source_overlay:
            git("apply", "--whitespace=error-all", "-", data=args.source_overlay.read_bytes())
        for path, blob in META["src_blobs"].items():
            assert git("hash-object", path).decode().strip() == blob, path
        git("add", "--", "src")
        old_tree, new_tree = META["source_slice_trees"]
        assert git("write-tree").decode().strip() == old_tree
        ui = (root / "src/ui/settings/modules.rs").read_text()
        stock = (root / "src/ui/settings/modules/tests.rs").read_text()
        function = ui[ui.index("fn export_badge("):ui.index("fn type_icon(")]
        test = stock[stock.index("#[::core::prelude::v1::test]\nfn module_badge_distinguishes_"):]
        assert test.count("#[::core::prelude::v1::test]") == 1
        assert ui.count("export_badge(snapshot, &self.draft, export)") == 1
        (root / "src/badge.rs").write_text(function + test)
        (root / "src/oracle.rs").write_bytes((HERE / "oracle.rs").read_bytes())
        results = []
        for variant, expected_tree in [("before", old_tree), ("after", new_tree)]:
            if variant == "after":
                git("apply", "--index", "--whitespace=error-all", "--check", "-", data=patch)
                git("apply", "--index", "--whitespace=error-all", "-", data=patch)
                git("diff", "--cached", "--check", old_tree)
                assert git("hash-object", CAT).decode().strip() == META["new_catalog_blob"]
            assert git("write-tree").decode().strip() == expected_tree
            assert sum(p.read_text().count("#[test]") for p in
                       (root / "src/settings").rglob("*.rs")) == 61
            print(variant, "source OK", expected_tree, flush=True)
            if not args.native:
                continue
            deps = args.deps.resolve()
            cmd = [args.rustc, "--edition=2024", "--test", "src/oracle.rs",
                   "--crate-name", "model_badge", "-Cdebuginfo=0", "-Cstrip=symbols",
                   "-Ccodegen-units=1", "-L", f"dependency={deps}", "-o", "probe"]
            for dep, supplied in [("proteus_contracts", args.contracts),
                                  ("serde", args.serde), ("serde_json", args.serde_json)]:
                libs = [supplied.resolve()] if supplied else list(deps.glob(f"lib{dep}-*.rlib"))
                assert len(libs) == 1 and libs[0].is_file(), (dep, libs)
                cmd += ["--extern", f"{dep}={libs[0]}"]
            run(*cmd, cwd=root)
            report = run("./probe", "--test-threads=1", "--nocapture", cwd=root).decode()
            print(report, flush=True)
            assert "65 passed; 0 failed; 0 ignored" in report
            assert "model rows 18432" in report and "other slot rows 24" in report
            results.append(re.sub(r"finished in [0-9.]+s", "finished", report))
            (root / "probe").unlink()  # Only the temporary fixture executable just built here.
        if args.native:
            assert len(results) == 2 and results[0] == results[1]
        git("apply", "--index", "--reverse", "--whitespace=error-all", "--check", "-", data=patch)
        git("apply", "--index", "--reverse", "--whitespace=error-all", "-", data=patch)
        assert git("write-tree").decode().strip() == old_tree
        print("Restored pinned inputs. Native fixtures executed:", bool(args.native))


if __name__ == "__main__":
    main()

