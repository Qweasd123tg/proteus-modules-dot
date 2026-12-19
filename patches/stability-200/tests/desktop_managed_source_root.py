"""Check managed cache ownership in real isolated temporary Git repositories."""
from pathlib import Path
import os
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True,
                                   stderr=subprocess.DEVNULL).strip()


def commit(repo, note):
    git(repo, "add", "ordinary-settings.txt")
    git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", note)
    return git(repo, "rev-parse", "HEAD")


def check(script, fixed, mode):
    with tempfile.TemporaryDirectory(prefix="proteus-desktop-cache-") as tmp:
        base = Path(tmp)
        repo = base / "desktop"
        repo.mkdir()
        git(repo, "init", "-b", "fixture-work")
        config = repo / "ordinary-settings.txt"
        config.write_text("old value\n")
        older = commit(repo, "old")
        config.write_text("my current value\n")
        current = commit(repo, "current")
        managed = repo / "build/sources/component"
        managed.parent.mkdir(parents=True)
        spec = {"env": "PROTEUS_REPO_FIXTURE", "local": "../development", "marker": "ordinary-settings.txt",
                "url": "this-fixture-must-never-fetch", "rev": older}
        env = {**os.environ, "GIT_TRACE": str(base / "selected.trace")}
        env.pop("PROTEUS_REPO_FIXTURE", None)
        if mode == "invalid":
            managed.mkdir()
        elif mode == "worktree":
            git(repo, "worktree", "add", "--detach", str(managed), older)
        else:
            override = base / "dev source"
            override.mkdir()
            (override / spec["marker"]).touch()
            env["PROTEUS_REPO_FIXTURE"] = str(override)
        func = runpy.run_path(str(script))["_resolve"]
        func.__globals__["ROOT"] = repo
        with patch.dict(os.environ, env, clear=True):
            try:
                got = func("component", spec, pinned=(mode != "explicit"))
            except SystemExit as error:
                assert fixed and mode == "invalid", (fixed, mode, str(error))
                assert "Expected a managed Git checkout" in str(error)
            else:
                assert not (fixed and mode == "invalid")
                assert got == (override if mode == "explicit" else managed)
        switched = mode == "invalid" and not fixed
        assert git(repo, "rev-parse", "HEAD") == (older if switched else current)
        assert config.read_text() == ("old value\n" if switched else "my current value\n")
        if not switched:
            assert git(repo, "symbolic-ref", "--short", "HEAD") == "fixture-work"
        trace_file = Path(env["GIT_TRACE"])
        if trace_file.exists():
            trace = trace_file.read_text()
            assert "git fetch" not in trace
            if mode == "invalid" and fixed:
                assert "git checkout" not in trace
        print("after" if fixed else "before", mode, "PASS")


for fixed, filename in enumerate(sys.argv[1:3]):
    for mode in ("invalid", "worktree", "explicit"):
        check(Path(filename), fixed, mode)
