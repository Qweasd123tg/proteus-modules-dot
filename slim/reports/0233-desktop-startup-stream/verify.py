"""Prepare the exact headless Desktop chat batch slice and optionally run its tests.

Default is source-only. For --native, provide matching prebuilt rlibs in --deps,
including async_channel (or --async-channel to supply it separately).
Exact source: queue drain, TextRun, batch iterator, attach_core, six stock tests.
Instrumented: apply_batch body observer only; mock pump, GPUI, metrics sink.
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
    src = root / "src"
    chat = src / "ui/chat"
    def between(text, start, stop):
        i = text.index(start)
        return text[i:text.index(stop, i)]
    conn = (src / "connection.rs").read_text()
    attach = between((chat / "mod.rs").read_text(), "    pub(super) fn attach_core(", "    pub(in crate::ui) fn resume_failed")
    pump = (chat / "pump.rs").read_text()
    apply = between(pump, "    pub(super) fn apply_batch(", "    // One timer per active session.")
    body = between(apply, "match item {", "        });\n        self.schedule_generation_metrics(cx);")
    # Observe each exact BatchItem instead of running the GPUI/session reducer.
    apply = apply.replace(body, "{ shown = true; self.observe(item);\n")
    first = "crate::connection::take_initial_events" if variant == "before" else "stream_batch::initial_batch"
    assert ("let initial = "+first+"(&events);\n"
            "        self.api = Some(api);\n"
            "        self._pump = Some(pump::start(events, cx));\n"
            "        self.apply_batch(initial, cx);\n"
            "        self.load_config(cx);") in attach
    assert apply.count("self.schedule_generation_metrics(cx)") == 1
    live = between(pump, "pub(super) fn start(", "impl Chat {")
    assert "while let Ok(first) = events.recv().await" in live and "ready_batch(first, &events)" in live
    assert "yield_after_batch().await;" in live
    assert "stream_batch::ready_batch(first.map_err(" in (chat / "mobile/projection.rs").read_text()
    assert "async_channel::bounded(128)" in conn
    assert "mod connection;" in (src / "main.rs").read_text()
    assert "pub mod connection;" not in (src / "main.rs").read_text()
    if variant == "after":
        assert not any(tok in f.read_text() for f in [src/"connection.rs", chat/"mod.rs",chat/"pump.rs",chat/"stream_batch.rs"]
                       for tok in ["take_initial_events", "impl Into<ReadyBatch>", "impl From<Vec<PumpItem>>"])
    connection = between(conn,"pub enum PumpItem", "/// Streams session events")
    text = (src / "transcript/text_run.rs").read_text()
    transcript = text[:text.index("/// Original per-event effects")].replace("use super::{Change, Transcript};", "")
    transcript += between(text,"struct Delta<'a>", "impl Transcript {")
    stream = (chat / "stream_batch.rs").read_text().split("#[cfg(test)]\nmod tests;")[0]
    t = (chat / "stream_batch/tests.rs").read_text()
    t = t[:t.index("fn apply_snapshot")].replace("use crate::transcript::Change;", "").replace("use crate::ui::chat::{Session, history::History};", "") + between(t, "fn run(events:","#[test]\nfn cursor_gates")
    sched = (chat / "stream_batch/tests/scheduling.rs").read_text()
    sched = sched[:sched.index("#[test]\nfn text_reducer_matches")] + sched[sched.index("struct WakeCount"):]
    assert sum(s.count("#[test]") for s in [connection, t, sched])==6
    mock = (HERE/"oracle.rs").read_text()
    for key, value in dict(connection=connection,transcript=transcript,stream=stream,tests=t,
                            scheduling=sched,attach=attach,apply=apply).items():
        tag = "/*"+key+"*/"
        assert mock.count(tag)==1
        mock=mock.replace(tag,value)
    (src / "probe.rs").write_text(mock)
    # Desktop paint, timer, and mobile transport are not runtime-tested; freeze them by source.
    return [body, live, pump[pump.index("    // One timer per active session."):],
            stream[stream.index("pub(super) fn ready_batch("):stream.index("impl From<" if variant=="before" else "impl ReadyBatch {")],
            stream[stream.index("impl ReadyBatch {"):]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--source-overlay", type=Path,
                        help="Local-only: reconstruct changed inputs from 19d44da3. All 15 blob IDs are checked.")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--rustc", default="rustc")
    parser.add_argument("--deps", type=Path)
    parser.add_argument("--contracts", type=Path)
    parser.add_argument("--uuid", type=Path)
    parser.add_argument("--async-channel", type=Path)
    parser.add_argument("--serde-json", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if args.native and not args.deps:
        parser.error("--native requires --deps")
    patch = args.patch.read_bytes()
    assert hashlib.sha256(patch).hexdigest() == META["candidate_sha256"]
    pin = OLD if args.source_overlay else META["desktop"]
    with tempfile.TemporaryDirectory(prefix="desktop-stream-") as tmp:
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
        git("add", "--", "src", "Cargo.toml")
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
            deps = args.deps.resolve()
            cmd = [args.rustc, "--edition=2024", "--test", "src/probe.rs",
                   "--crate-name", "chat_batches", "-Cdebuginfo=0", "-Cstrip=symbols",
                   "-Ccodegen-units=1", "-L", f"dependency={deps}", "-o", "probe"]
            for dep, supplied in [("proteus_contracts", args.contracts),
                                  ("uuid", args.uuid), ("serde_json", args.serde_json),
                                  ("async_channel", args.async_channel)]:
                libs = [supplied.resolve()] if supplied else list(deps.glob(f"lib{dep}-*.rlib"))
                assert len(libs) == 1 and libs[0].is_file(), (dep, libs)
                if libs[0].parent!=deps:
                    cmd += ["-L", f"dependency={libs[0].parent}"]
                cmd += ["--extern", f"{dep}={libs[0]}"]
            run(*cmd, cwd=root)
            report = subprocess.run(["./probe","--test-threads=1","--nocapture"], cwd=root, check=True,
                                    env=ENV,stdout=subprocess.PIPE, timeout=65).stdout.decode()
            print(report,flush=True)
            assert "7 passed; 0 failed; 0 ignored" in report
            trace = (root/"batches.txt").read_bytes()
            (root/"batches.txt").unlink()
            print("traces:",len(trace.splitlines()),"SHA-256:",hashlib.sha256(trace).hexdigest(),flush=True)
            results.append(trace)
            (root/"probe").unlink()
        assert stable[0]==stable[1]
        if args.native:
            assert len(results)==2 and results[0]==results[1]
            print("All observations match across both runs; GUI and session reducer not exercised.")
        git("apply", "--index", "--reverse", "--whitespace=error-all", "--check", "-", data=patch)
        git("apply", "--index", "--reverse", "--whitespace=error-all", "-", data=patch)
        assert git("write-tree").decode().strip() == old_tree
        print("Restored pinned inputs. Native fixtures executed:", bool(args.native))


if __name__ == "__main__":
    main()
