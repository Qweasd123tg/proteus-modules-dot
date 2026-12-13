"""Verify the Desktop package invalidation gate in an isolated tree.

By default this only validates source hashes and patch application. --native
requires rustc and uses the standard library. No GPUI, network, packages, actual
processes or profiles. The immediate scheduling and observer seams are isolated;
the generated fixture compiles the two original message branches, startup guard,
view filter, weak recipient registry and App::defer function body.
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
    src = root / "src"
    ui = src / "ui"
    dec = ui / "extensions/declarative"
    vendor = root / "vendor/gpui-fast/src"
    def between(text, start, stop):
        i = text.index(start)
        return text[i:text.index(stop, i)]
    package = (root / "Cargo.toml").read_text()
    modules = (dec / "mod.rs").read_text()
    rt = (dec / "runtime.rs").read_text()
    inv = (dec / "runtime/invalidation.rs").read_text()
    protocol = (src / "declarative/protocol.rs").read_text()
    assert "[lib]" not in package
    for text, name in [((src/"main.rs").read_text(), "ui"), ((ui/"mod.rs").read_text(), "extensions"),
                       ((ui/"extensions/mod.rs").read_text(), "declarative"), (modules, "runtime"), (rt,"invalidation")]:
        assert "\nmod "+name+";" in "\n"+text
    assert "pub(super) struct Runtime {" in rt
    assert "update: impl FnOnce(&mut T, &mut Context<T>) -> R," in (vendor/"app/entity_map.rs").read_text()
    assert "type Target = App;" in (vendor/"app/context.rs").read_text()
    assert "invalidation::runtimes(extension, cx)" in (dec/"runtime/documents.rs").read_text()
    assert "use super::runtimes;" in (dec/"runtime/invalidation/live_runtime_registry.rs").read_text()
    assert "settings_invalidation_advances_content_generation_without_a_mounted_runtime" in inv
    if variant=="after":
        for name in ["invalidate_preview", "invalidate_surfaces", "invalidate_content", "broadcast_kind"]:
            assert name not in inv and name not in rt
    matching = inv[inv.index("    fn invalidate_matching("):]
    assert matching.index("if self.process.is_none()")<matching.index("let views: Vec<_>")<matching.index("self.render(&view, cx)")
    methods = inv[:inv.index("#[cfg(test)]")].replace("use gpui_kit::*;", "use crate::{App, Entity, Context};")
    signals = between(rt,"            Signal::Message(Incoming::InvalidateSurfaces", "            Signal::Message(Incoming::ContentError")
    assert signals.count("cx.defer(move |cx| invalidation::broadcast")==2
    registry = between(modules, "#[derive(Default)]\nstruct LiveRuntimes(","fn runtime_of(")
    scope = between(protocol, "pub enum SurfaceKind {", "\n}")
    scope += "\n}"
    assert scope.count(",") == 7
    extension_id = between(rt,"    pub(super) fn extension_id(", "    fn session_dir(")
    app = (vendor/"app.rs").read_text()
    defer = between(app, "    pub fn defer(&mut self,", "\n    }")+"\n    }\n"
    assert "self.push_effect(Effect::Defer" in defer
    mock = (HERE/"oracle.rs").read_text()
    for key,value in dict(invalidation=methods,signals=signals,registry=registry,kind="#[derive(Clone, Copy, PartialEq, Eq, Debug)]\n"+scope,
                           extension_id=extension_id,defer=defer).items():
        tag="/*"+key+"*/"
        assert mock.count(tag)==1, key
        mock=mock.replace(tag,value)
    (src/"probe.rs").write_text(mock)
    return [signals,registry,scope,extension_id,defer,matching,
            between(inv,"pub(super) fn runtimes(","fn broadcast_")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--source-overlay", type=Path,
                        help="Local-only: reconstruct changed inputs from 19d44da3. All 13 blob IDs are checked.")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--rustc", default="rustc")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    patch = args.patch.read_bytes()
    assert hashlib.sha256(patch).hexdigest() == META["candidate_sha256"]
    pin = OLD if args.source_overlay else META["desktop"]
    with tempfile.TemporaryDirectory(prefix="desktop-invalidation-") as tmp:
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
        git("add", "--", "src", "vendor", "Cargo.toml")
        old_tree, new_tree = META["source_slice_trees"]
        assert git("write-tree").decode().strip() == old_tree
        results, stable = [], []
        for variant, expected_tree in [("before", old_tree), ("after", new_tree)]:
            if variant == "after":
                git("apply", "--index", "--whitespace=error-all", "--check", "-", data=patch)
                git("apply", "--index", "--whitespace=error-all", "-", data=patch)
                git("diff", "--cached", "--check", old_tree)
                for path, blob in META["new_blobs"].items():
                    assert git("hash-object", path).decode().strip() == blob, path
            assert git("write-tree").decode().strip() == expected_tree
            stable.append(extract(root, variant))
            print(variant, "source OK", expected_tree, flush=True)
            if not args.native:
                continue
            run(args.rustc,"--edition=2024","--test","src/probe.rs","--crate-name","invalidation",
                "-Cdebuginfo=0","-Cstrip=symbols","-Ccodegen-units=1","-o","probe",cwd=root)
            report = subprocess.run(["./probe","--test-threads=1","--nocapture"], cwd=root, check=True,
                                    env=ENV,stdout=subprocess.PIPE, timeout=65).stdout.decode()
            print(report,flush=True)
            assert "2 passed; 0 failed; 0 ignored" in report
            trace = (root/"updates.txt").read_bytes()
            (root/"updates.txt").unlink()
            print("traces:",len(trace.splitlines()),"SHA-256:",hashlib.sha256(trace).hexdigest(),flush=True)
            assert len(trace.splitlines()) == 2048
            results.append(trace)
            (root/"probe").unlink()
        assert stable[0]==stable[1]
        if args.native:
            assert len(results)==2 and results[0]==results[1]
            print("All observations match across both runs; GPUI, rendering, queues and OS processes not exercised.")
        git("apply", "--index", "--reverse", "--whitespace=error-all", "--check", "-", data=patch)
        git("apply", "--index", "--reverse", "--whitespace=error-all", "-", data=patch)
        assert git("write-tree").decode().strip() == old_tree
        print("Restored pinned inputs. Native fixtures executed:", bool(args.native))


if __name__ == "__main__":
    main()
