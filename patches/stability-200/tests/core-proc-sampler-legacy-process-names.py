#!/usr/bin/env python3
"""Test the actual Linux sampler with short-lived, ordinary sleep children.

Run with the path to the production proc_sampler.py, optionally followed by
the unpatched version to demonstrate the regression. Requires Linux /proc.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


def load(path):
    spec = importlib.util.spec_from_file_location("proc_sampler_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def observe(mod, path):
    tree = mod.Tree(os.getpid())
    with subprocess.Popen([path, "15"]) as process:
        try:
            status = Path(f"/proc/{process.pid}/status")
            for _ in range(100):
                if status.read_bytes().startswith(b"Name:\t" + os.path.basename(path) + b"\n"):
                    break
                time.sleep(0.01)
            else:
                raise AssertionError("child never reached its expected comm name")
            with tempfile.TemporaryDirectory() as out:
                log = Path(out) / "samples.jsonl"
                with mod.Recorder(tree, log) as recorder:
                    recorder.mark("test")
                    sample = recorder.sample()
                _, recorded, summary = map(json.loads, log.read_text(encoding="utf-8").splitlines())
                assert summary["observed_processes"] > 0
            rows = [r for r in sample["processes"] if r["pid"] == process.pid]
            if not rows:
                return False
            row, = rows
            assert row["start_ticks"] == tree.owned[process.pid]
            assert row["parent"] == os.getpid()
            assert row["Threads"] == 1
            assert row["pid"] not in sample["memory_incomplete_pids"]
            assert "status" not in row["errors"]
            assert row["name"] == os.path.basename(path).decode("utf-8", "replace")
            assert row["exe"].encode(sys.getfilesystemencoding(), "surrogateescape") == path
            assert row["Rss"] > 0
            saved, = [r for r in recorded["processes"] if r["pid"] == process.pid]
            assert saved["exe"] == path.decode("utf-8", "replace")
            assert "argv" not in saved
            return True
        finally:
            process.terminate()
            process.wait(timeout=3)


def main():
    with tempfile.TemporaryDirectory() as d:
        paths = [os.fsencode(d) + b"/" + name for name in (b"plain-sleep", b"old-\xff-name", "чaт".encode())]
        for path in paths:
            shutil.copyfile(os.fsencode(shutil.which("sleep")), path)
            os.chmod(path, 0o700)
        actual = [observe(load(sys.argv[1]), path) for path in paths]
        assert actual == [True, True, True], actual
        if len(sys.argv) == 3:
            old = [observe(load(sys.argv[2]), path) for path in paths]
            assert old == [True, False, True], old
            print(f"Unpatched: {old}; patched: {actual}")
        else:
            print(f"Patched: {actual}")


if __name__ == "__main__":
    main()
