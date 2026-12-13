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
    """Keep the page's selection, ownership, dedup, and row boundaries. Replace only GPUI painting."""
    src = root / "src"
    text = (src / "ui/settings/tools.rs").read_text()
    def between(text, start, stop):
        i = text.index(start)
        return text[i:text.index(stop, i)]
    page = between(text, "pub(super) fn tools_page", "        bodies.extend(self.tool_groups(cx));")
    page = page.replace("pub(super) fn tools_page", "fn tools_page")
    page = page.replace(between(page, "        let enabled =", "        let mut bodies"), "")
    group = between(text, "    fn tool_pack_group(", "    /// Tools not actually placed")
    marker = "        let mut shown = " if variant == "before" else "        let mut shown: HashSet"
    header = between(group, "        let key = pack_key(", marker)
    assert "rows = vec![self.spotted(" in header
    group = group.replace(header, "        let mut rows = vec![Row::Header(plugin.id.clone(), pack.id.clone())];\n")
    missing = between(group, "                rows.push(\n                    item_row(", "            }\n        }\n        if pack.tools.is_empty()")
    assert 'hashed_id("pack-missing-name", &(&plugin.id, &pack.id, name))' in missing
    assert 'chip("нет в списке инструментов", Tone::Warning, cx)' in missing
    assert 'filter(|tool| tool.runtime_managed || self.draft.tools.contains(&tool.name))' in text
    assert 'format!("Инструменты · {enabled} из {}", snapshot.tools.len())' in text
    assert 'format!("{} / {}", plugin.id, pack.id)' in header
    assert 'note("Пакет не сообщил инструментов.", cx)' in text
    copy = "name.clone()" if variant == "before" else "name.to_owned()"
    assert copy in missing
    group = group.replace(missing, f"                let text = {copy};\n"
                          "                assert_eq!(key_hash((&plugin.id, &pack.id, name)), key_hash((&plugin.id, &pack.id, &text)));\n"
                          "                rows.push(Row::Missing(text));\n")
    if variant == "after":
        assert group.index("names.find_map(pick)?") < group.index("let mut rows =") < group.index("let mut shown:")
        assert group.count("pack.tools.iter()") == 1
        assert "first.into_iter().chain(rest)" in group
    empty = between(group, '            rows.push(note("Пакет', "        }\n        rows.extend(self.params")
    group = group.replace(empty, "            rows.push(Row::Empty);\n")
    params = "rows.extend(self.params_disclosure(TOOL_SLOT, &pack.id, cx));"
    assert group.count(params) == 1
    group = group.replace(params, "rows.push(Row::Params(pack.id.clone()));")
    assert group.count("self.tool_row(tool, cx)") == 1
    (src / "extracted.rs").write_text("impl View<'_> {\n" + page + "bodies\n}\n" + group + "\n}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--source-overlay", type=Path,
                        help="Local-only: reconstruct two changed inputs from 19d44da3. All 19 blob IDs are checked.")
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
    with tempfile.TemporaryDirectory(prefix="desktop-tool-pack-") as tmp:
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
        results, workloads = [], []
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
                   "--crate-name", "tool_packs", "-Cdebuginfo=0", "-Cstrip=symbols",
                   "-Ccodegen-units=1", "-L", f"dependency={deps}", "-o", "probe"]
            for dep, supplied in [("proteus_contracts", args.contracts),
                                  ("serde", args.serde), ("serde_json", args.serde_json)]:
                libs = [supplied.resolve()] if supplied else list(deps.glob(f"lib{dep}-*.rlib"))
                assert len(libs) == 1 and libs[0].is_file(), (dep, libs)
                cmd += ["--extern", f"{dep}={libs[0]}"]
            run(*cmd, cwd=root)
            report = run("./probe", "--test-threads=1", "--nocapture", cwd=root).decode()
            trace = (root / "rows.txt").read_bytes()
            (root / "rows.txt").unlink()
            print(report, flush=True)
            assert "64 passed; 0 failed; 0 ignored" in report
            assert len(trace.splitlines()) == 4608
            print("4608 row sets; SHA-256:", hashlib.sha256(trace).hexdigest(), flush=True)
            results.append(trace)
            workloads.append([tuple(map(int, l.split())) for l in (root / "counts.txt").read_text().splitlines()])
            (root / "counts.txt").unlink()
            (root / "probe").unlink()  # Only the temporary fixture executable just built here.
        if args.native:
            assert len(results) == 2 and results[0] == results[1]
            before, after = workloads
            assert len(before) == len(after) == 4608
            assert all(a <= b and c <= d for (a, c), (b, d) in zip(after, before))
            print("Per-case UI lookup/owner call increases: 0/4608")
        git("apply", "--index", "--reverse", "--whitespace=error-all", "--check", "-", data=patch)
        git("apply", "--index", "--reverse", "--whitespace=error-all", "-", data=patch)
        assert git("write-tree").decode().strip() == old_tree
        print("Restored pinned inputs. Native fixtures executed:", bool(args.native))


if __name__ == "__main__":
    main()
