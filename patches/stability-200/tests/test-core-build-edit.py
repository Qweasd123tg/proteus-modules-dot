import errno
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import tempfile
from unittest.mock import patch

OLD = b"pub const CHAT_BUILD: &str = \"old-iteration-marker\";\n" + b"// preserve me\n" * 20
NEW = OLD.replace(b"old-iteration-marker", b"new-iteration-marker", 1)
THEIR_EDIT = OLD + b"// typed concurrently\n"

def verify(script, fixed, scenario):
    with tempfile.TemporaryDirectory(prefix="proteus-iteration-proof-") as scratch:
        root = Path(scratch)
        project, output = root / "repo", root / "results"
        source = project / "sample.rs"
        project.mkdir()
        source.write_bytes(OLD)
        source.chmod(0o751)
        (project / "Cargo.toml").write_text('[package]\nname = "fixture"\nversion = "0.0.0"\n')
        (project / "Cargo.lock").write_text('version = 4\n')

        def git(*args):
            return subprocess.check_output(["git", "-C", str(project), *args],
                                           stderr=subprocess.DEVNULL, text=True).strip()
        git("init")
        git("config", "core.filemode", "true")
        git("add", "sample.rs", "Cargo.toml", "Cargo.lock")
        git("-c", "user.email=fixture@example.invalid", "-c", "user.name=Fixture",
            "commit", "-m", "isolated benchmark proof")

        module = runpy.run_path(str(script))
        main = module["main"]
        env = main.__globals__
        real_open = Path.open
        real_replace = os.replace
        writes = 0
        builds = []
        interrupted = False

        # Keep the real CLI/state and git commands; don't invoke or need Cargo.
        def command_output(command, where):
            if command[0] in {"cargo", "rustc"}:
                return "synthetic no-Cargo fixture"
            return subprocess.check_output(command, cwd=where, text=True).strip()

        def build(_command, where, destination, name):
            assert where == project and destination == output
            builds.append(name)
            assert source.read_bytes() == (NEW if name.endswith("-edit") else OLD)
            if ((name.endswith("-noop") and scenario == "external-noop")
                    or (name.endswith("-edit") and scenario == "external-edit")):
                with real_open(source, "wb") as stream:
                    stream.write(THEIR_EDIT)
            if name.endswith("-edit") and scenario == "build-failed":
                raise RuntimeError("synthetic build failure")
            return {"phase": name, "wall_seconds": 0.01, "user_seconds": 0.01,
                    "system_seconds": 0.01, "wait4_maxrss_kib": 10}

        env.update(command_output=command_output, build=build)

        class PartialWrite:
            def __init__(self, stream, fail, interrupt):
                self.stream, self.fail, self.interrupt = stream, fail, interrupt
            def __enter__(self):
                self.stream.__enter__()
                return self
            def __exit__(self, *args):
                return self.stream.__exit__(*args)
            def __getattr__(self, name):
                return getattr(self.stream, name)
            def write(self, data):
                if self.fail:
                    # Real partial disk data, then a deterministic ENOSPC.
                    self.stream.write(data[:11])
                    self.stream.flush()
                    raise OSError(errno.ENOSPC, "synthetic source volume full")
                if self.interrupt:
                    self.stream.write(data)
                    self.stream.flush()
                    raise KeyboardInterrupt("immediately after publishing edited source")
                return self.stream.write(data)

        def open_source(path, *args, **kwargs):
            nonlocal writes
            stream = real_open(path, *args, **kwargs)
            mode = args[0] if args else kwargs.get("mode", "r")
            if (mode == "wb" and path.name == source.name
                    and (path == source or path.parent.name.startswith(".proteus-build-edit-"))):
                writes += 1
                fail = ((scenario == "edit-enospc" and writes == 1)
                        or (scenario == "restore-enospc" and writes == 2))
                stop = scenario == "interrupted-publish" and not fixed and writes == 1
                return PartialWrite(stream, fail, stop)
            return stream

        def replace(staged, destination):
            nonlocal interrupted
            real_replace(staged, destination)
            if (scenario == "interrupted-publish" and fixed and destination == source
                    and not interrupted):
                interrupted = True
                raise KeyboardInterrupt("immediately after publishing edited source")

        argv = [str(script), "--project", str(project), "--output", str(output),
                "--edit-file", "sample.rs", "--old", "old-iteration-marker",
                "--new", "new-iteration-marker", "--repeats", "1"]
        error = None
        with patch.object(sys, "argv", argv), patch.object(Path, "open", open_source), \
                patch.object(os, "replace", replace):
            try:
                main()
            except (OSError, RuntimeError, KeyboardInterrupt) as exc:
                error = exc

        known = source.read_bytes()
        assert (output / "source.original").read_bytes() == OLD
        assert stat.S_IMODE(source.stat().st_mode) == 0o751
        assert list(project.glob(".proteus-build-edit-*")) == []
        report = json.loads((output / "report.json").read_text())
        if error is None:
            assert report["status"] == "complete" and scenario == "normal"
            assert builds == ["warmup", "1-noop", "1-edit", "1-restore"]
        else:
            assert report["status"] == "failed", report
        if scenario == "normal":
            assert known == OLD and error is None
        elif scenario == "build-failed":
            assert known == OLD and "synthetic build failure" == str(error)
        elif scenario == "edit-enospc":
            assert known == (OLD if fixed else NEW[:11]) and error.errno == errno.ENOSPC
            assert builds == ["warmup", "1-noop"]
        elif scenario == "restore-enospc":
            assert known == (NEW if fixed else OLD[:11]) and error.errno == errno.ENOSPC
            assert builds == ["warmup", "1-noop", "1-edit"]
        elif scenario == "interrupted-publish":
            assert isinstance(error, KeyboardInterrupt)
            assert known == (OLD if fixed else NEW)
            assert builds == ["warmup", "1-noop"]
        else:
            assert known == THEIR_EDIT and "refusing to overwrite" in str(error)
        print(("after" if fixed else "before"), scenario, len(known), "PASS")

for fixed, script in enumerate(map(Path, sys.argv[1:3])):
    for scenario in ("normal", "edit-enospc", "restore-enospc", "interrupted-publish",
                     "external-noop", "external-edit", "build-failed"):
        verify(script, bool(fixed), scenario)
