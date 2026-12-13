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
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
META = json.loads((HERE / "source.json").read_text())
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
for key in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_OBJECT_DIRECTORY"):
    ENV.pop(key, None)
OLD = "19d44da359ef4827deb4bca2c02649a86b19e731"


def run(*args, cwd, data=None):
    return subprocess.run(args, input=data, cwd=cwd, stdout=subprocess.PIPE,
                          env=ENV, check=True).stdout


def extract(root, variant):
    """Extract pure source spans, not replacements for any GPUI callbacks."""
    ui = root / "src/ui/settings"
    tags = (ui / "tags.rs").read_text()
    edits = (ui / "editors.rs").read_text()
    fields = (ui / "fields.rs").read_text()
    tests = (ui / "tags/tests.rs").read_text()
    src = root / "src"
    (src / "tags").mkdir(exist_ok=True)
    (src / "tags/suggest.rs").write_bytes((ui / "tags/suggest.rs").read_bytes())
    def span(t, start, stop):
        at = t.index(start)
        return t[at:t.index(stop, at)]
    def imports(t, prefix):
        return "".join(line + "\n" for line in t.splitlines() if line.startswith(prefix))
    name = "pub(super) fn is_tag_field(" if variant == "before" else "fn tag_options("
    condition = span(fields, "let control = if ", " {\n            self.string_tags(").removeprefix("let control = if ")
    assert condition == ("tagged" if variant == "before" else "kind.is_tag_list()")
    fit = span(fields, "let short = matches!(", "let vertical = matches!(fit, Fit::Below);")
    assert fields.count("let kind = field_kind(field);") == 1
    actual = [
        imports(tags, "use proteus_contracts::domain::"),
        span(tags, name, "fn array("),
        span(tags, "fn tag_label(", "/// Occurrence identities"),
        span(tags, "fn added_value(", "impl SettingsView {"),
        span(edits, "fn text_leaves<'a>(", "#[cfg(test)]"),
        "fn shape(field: &ConfigField) -> (bool, Fit) { let kind = field_kind(field);",
        fit, f"({condition}, fit) }}",
        "mod tests { use super::*;",
        imports(tests, "use proteus_contracts::domain::"),
        span(tests, "#[::core::prelude::v1::test]", "fn with_view("), "}",
    ]
    assert actual[-2].count("#[::core::prelude::v1::test]") == 2
    assert tags.count("!self.snapshot().is_some_and(|snapshot| snapshot.writable)") == 1
    assert tags.count("self.tag_revision() == revision") == 0
    assert tags.count("this.tag_revision() == revision") == 1
    assert tags.count("array(current).filter(|current| *current == expected)") == 1
    (src / "extracted.rs").write_text("\n".join(actual))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--source-overlay", type=Path,
                        help="Local-only: reconstruct three changed inputs from 19d44da3. All 24 blob IDs are checked.")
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
    with tempfile.TemporaryDirectory(prefix="desktop-tag-fields-") as tmp:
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
        (root / "src/oracle.rs").write_bytes((HERE / "oracle.rs").read_bytes())
        results = []
        for variant, expected_tree in [("before", old_tree), ("after", new_tree)]:
            if variant == "after":
                git("apply", "--index", "--whitespace=error-all", "--check", "-", data=patch)
                git("apply", "--index", "--whitespace=error-all", "-", data=patch)
                git("diff", "--cached", "--check", old_tree)
                for path, blob in META["new_blobs"].items():
                    assert git("hash-object", path).decode().strip() == blob, path
            assert git("write-tree").decode().strip() == expected_tree
            assert sum(p.read_text().count("#[test]") for p in
                       (root / "src/settings").rglob("*.rs")) == 61
            extract(root, variant)
            print(variant, "source OK", expected_tree, flush=True)
            if not args.native:
                continue
            deps = args.deps.resolve()
            cmd = [args.rustc, "--edition=2024", "--test", "src/oracle.rs",
                   "--crate-name", "tag_fields", "-Cdebuginfo=0", "-Cstrip=symbols",
                   "-Ccodegen-units=1", "-L", f"dependency={deps}", "-o", "probe"]
            for dep, supplied in [("proteus_contracts", args.contracts),
                                  ("serde", args.serde), ("serde_json", args.serde_json)]:
                libs = [supplied.resolve()] if supplied else list(deps.glob(f"lib{dep}-*.rlib"))
                assert len(libs) == 1 and libs[0].is_file(), (dep, libs)
                cmd += ["--extern", f"{dep}={libs[0]}"]
            run(*cmd, cwd=root)
            report = run("./probe", "--test-threads=1", "--nocapture", cwd=root).decode()
            trace = [line for line in report.splitlines() if line.startswith("TRACE ")]
            print("\n".join(line for line in report.splitlines() if not line.startswith("TRACE ")),
                  flush=True)
            assert "66 passed; 0 failed; 0 ignored" in report
            assert len(trace) == 180
            print("180 cases, 1440 suggestion lists; SHA-256:",
                  hashlib.sha256("\n".join(trace).encode()).hexdigest(), flush=True)
            results.append(trace)
            (root / "probe").unlink()  # Only the temporary fixture executable just built here.
        if args.native:
            assert len(results) == 2 and results[0] == results[1]
        git("apply", "--index", "--reverse", "--whitespace=error-all", "--check", "-", data=patch)
        git("apply", "--index", "--reverse", "--whitespace=error-all", "-", data=patch)
        assert git("write-tree").decode().strip() == old_tree
        print("Restored pinned inputs. Native fixtures executed:", bool(args.native))


if __name__ == "__main__":
    main()
