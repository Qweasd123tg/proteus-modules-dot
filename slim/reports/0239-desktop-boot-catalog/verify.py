"""Desktop startup: verify exact source pins, reversibility and optional isolated Rust A/B.

Loads 10 pinned source inputs and 24 actual tabs files from a Desktop clone.
Rust gate: real boot selectors/constructors and Workspace::finish_startup,
the original 19 startup test functions rehosted against in-memory API and
Codex doubles, actual tab-layout crate tests, plus a lifecycle sweep. This is
not the stock GPUI executable, live networking, Codex, background pumps or an
end-to-end startup measurement. No user profile is read. With --native, pass
--deps /path/to/debug/deps holding one compatible rlib for each of anyhow,
serde (derive + rc), serde_json; alternatively set each explicit --extern flag.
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
    src=root/'src'
    ui=src/'ui'
    startup=(ui/'workspace/startup.rs').read_text()
    workspace=(ui/'workspace.rs').read_text()
    tests=(ui/'workspace/startup/tests.rs').read_text()
    chats=(ui/'chats.rs').read_text()
    codex=(ui/'chats/codex/catalog.rs').read_text()
    launch=(src/'launch.rs').read_text()
    agent=(src/'conversations.rs').read_text()
    def part(text,start,stop):
        i=text.index(start)
        return text[i:text.index(stop,i)]
    assert "[lib]" not in (root/"Cargo.toml").read_text()
    assert "mod ui;" in (src/"main.rs").read_text()
    assert "mod workspace;" in (ui/"mod.rs").read_text()
    assert "pub(super) mod startup;" in workspace
    assert "pub(super) struct Boot {" in startup
    assert startup.count("..Boot::default()")==3
    assert 'api.sessions()' not in startup
    assert 'self.insert_codex_chat(opened, boot.codex_models.clone()' in workspace
    assert workspace.count('self.refresh_sessions(cx);')==1
    assert workspace.count('self.refresh_codex_sessions(cx);')==1
    for snippet in ["if self.api().is_none()","if self.sessions_loading","api.sessions()",
                    "if epoch != this.session_catalog_epoch", "this.sessions_arrived",
                    "this.set_sessions(sessions, cx);"]:
        assert snippet in chats
    assert 'self.sessions_arrived.get_or_insert_with(Instant::now);' in codex
    assert 'if !path.starts_with("/events")' in tests
    assert '"/sessions" => serde_json::to_value(catalog)' in tests
    assert tests.count("#[test]")==19 and tests.count("server.calls()")==8
    dead="assert!(boot.sessions.is_empty());"
    one="assert!(boot.projects.keys().eq(boot.startup.iter()));"
    two="assert!(boot.projects.keys().eq(boot.resumed.iter()));"
    if variant=="before":
        assert tests.count(dead)==4
        assert startup.count("pub sessions: Vec<ConversationSummary>,")==1
        assert workspace.count("self.sessions = boot.sessions;")==1
        assert "self.sessions_arrived = (!self.sessions.is_empty()).then(Instant::now);" in workspace
    else:
        assert tests.count(one)==3 and tests.count(two)==1
        assert "boot.sessions" not in workspace+tests
        assert "ConversationSummary" not in startup
        assert "self.sessions = Vec::new();" in workspace
        assert "self.sessions_arrived = None;" in workspace
    boot = (part(startup, "use std::collections::HashMap;", "#[cfg(test)]")+
            part(startup, "/// The pre-graphics worker", "impl Preparation {")+
            part(startup, "#[derive(Default)]\npub(super) struct Boot {", "pub(super) fn boot(")+
            startup[startup.index("#[cfg(test)]\nfn boot_spaces_with("):])
    finish=part(workspace,"    fn finish_startup(","    pub(super) fn api(")
    assert finish.count("cx.notify();")==1
    mock=(HERE/"oracle.rs").read_text()
    for key,value in dict(
            boot=boot, finish=finish,
            launch=part(launch,"#[derive(Clone)]\npub enum Target", "/// Command line:"),
            agent=part(agent, "#[derive(Clone, Copy, Debug, Default,", "impl AgentKind"),
            testcases=part(tests,"#[test]\nfn startup_resumes_split_chats","fn codex_peer_many("),
            paths=part(tests,"fn paths(", "struct Server {"),
            server=part(tests,"    fn start(dirs:", "    fn start_in_with_suggestion(")).items():
        tag="/*"+key+"*/"
        assert mock.count(tag)==1,key
        mock=mock.replace(tag,value)
    (src/"probe.rs").write_text(mock)
    return [startup[startup.index("fn required_chats("):],
            tests.replace(one,dead).replace(two,dead),
            finish.replace("self.sessions = Vec::new();","self.sessions = boot.sessions;")
                  .replace("self.sessions_arrived = None;",
                           "self.sessions_arrived = (!self.sessions.is_empty()).then(Instant::now);"),
            chats,codex]


def resolve(args):
    externs=dict(v.split("=",1) for v in args.extern)
    flags=["-L","dependency="+str(args.deps.resolve())]
    for key in ["anyhow","serde","serde_json"]:
        if key in externs:
            lib=Path(externs[key])
        else:
            libs=list(args.deps.glob("lib"+key+"-*.rlib"))
            if len(libs)!=1:
                raise RuntimeError("Pass --extern "+key+"=/path/to/the/correct.rlib")
            lib=libs[0]
        assert lib.is_file()
        flags.extend(["--extern",key+"="+str(lib.resolve())])
    return flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--source-overlay", type=Path,
                        help="Local-only: reconstruct changed inputs from 19d44da3. All 34 blob IDs are checked.")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--rustc", default="rustc")
    parser.add_argument("--deps",type=Path)
    parser.add_argument("--extern",action="append",default=[])
    args = parser.parse_args()
    if args.native and not args.deps:
        parser.error("--native requires --deps")
    if not __debug__:
        parser.error("Assertions must be enabled")
    patch = args.patch.read_bytes()
    assert hashlib.sha256(patch).hexdigest() == META["candidate_sha256"]
    pin = OLD if args.source_overlay else META["desktop"]
    with tempfile.TemporaryDirectory(prefix="desktop-boot-") as tmp:
        root = Path(tmp).resolve()
        ENV["TMPDIR"] = str(root)
        def git(*cmd, data=None):
            return run("git", *cmd, cwd=root, data=data)
        git("init", "--quiet")
        ENV["CARGO_MANIFEST_DIR"] = str(root)
        tab_blobs=json.loads((HERE/"tabs.json").read_text())
        all_blobs={**META["src_blobs"], **tab_blobs}
        for path in all_blobs:
            if args.source_overlay and path=="crates/tabs/src/shape.rs":
                continue
            target = root / path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(run("git", "show", pin + ":" + path, cwd=args.desktop))
        if args.source_overlay:
            git("apply", "--whitespace=error-all", "-", data=args.source_overlay.read_bytes())
            git("apply", "--whitespace=error-all", "-", data=(HERE/"tabs-only.diff").read_bytes())
        for path, blob in all_blobs.items():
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
            run(args.rustc,"--edition=2024","--test","src/probe.rs","--crate-name","startup_probe", *resolve(args),
                "-Cdebuginfo=0","-Cstrip=symbols","-Ccodegen-units=1","-o","probe",cwd=root)
            report = subprocess.run(["./probe","--test-threads=1","--nocapture","--quiet"], cwd=root, check=True,
                                    env=ENV,stdout=subprocess.PIPE, timeout=65).stdout.decode()
            print(report,flush=True)
            assert "106 passed; 0 failed; 0 ignored" in report
            trace = (root/"updates.txt").read_bytes()
            (root/"updates.txt").unlink()
            print("traces:",len(trace.splitlines()),"SHA-256:",hashlib.sha256(trace).hexdigest(),flush=True)
            assert len(trace.splitlines()) == 1536
            results.append(trace)
            (root/"probe").unlink()
        assert stable[0]==stable[1]
        if args.native:
            assert len(results)==2 and results[0]==results[1]
            print("All observations match across both runs; GPUI, HTTP, pumps and Codex binaries not exercised.")
        git("apply", "--index", "--reverse", "--whitespace=error-all", "--check", "-", data=patch)
        git("apply", "--index", "--reverse", "--whitespace=error-all", "-", data=patch)
        assert git("write-tree").decode().strip() == old_tree
        print("Restored pinned inputs. Native fixtures executed:", bool(args.native))


if __name__ == "__main__":
    main()
