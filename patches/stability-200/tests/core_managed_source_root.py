import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

def git(cwd,*args):
    return subprocess.check_output(["git","-C",str(cwd),*args],text=True,stderr=subprocess.DEVNULL).strip()

def commit(cwd,msg):
    git(cwd,"add",".")
    git(cwd,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-m",msg)
    return git(cwd,"rev-parse","HEAD")

def fixture(variant,script,kind):
    with tempfile.TemporaryDirectory(prefix="proteus managed root proof ") as temp:
        outer=Path(temp)
        repo=outer/"enclosing Core repo"
        repo.mkdir()
        git(repo,"init","-b","user-work")
        (repo/"tracked.txt").write_text("prior fixture content\n")
        pin=commit(repo,"prior position")
        (repo/"tracked.txt").write_text("current developer content\n")
        spec={"modules":{"rev":pin,"env":"FIXTURE_PROTEUS_MODULES_SOURCE","marker":"tracked.txt",
                         "local":"../fixture-sibling","url":"this-fixture-must-not-fetch"}}
        (repo/"repositories.json").write_text(json.dumps(spec))
        branch_head=commit(repo,"current position")
        managed=repo/"target/sources/modules"
        managed.parent.mkdir(parents=True)
        ns=runpy.run_path(str(script))
        ns["select_source"].__globals__["ROOT"]=repo
        old=(variant=="before")
        tracepath=outer/"git-trace.txt"
        env={**os.environ,"GIT_TRACE":str(tracepath)}
        env.pop("FIXTURE_PROTEUS_MODULES_SOURCE",None)

        if kind in ("nested-select","nested-check"):
            managed.mkdir()
        elif kind=="worktree":
            git(repo,"worktree","add","--detach",str(managed),pin)
        elif kind=="alias-worktree":
            true=outer/"actual worktree with spaces ю"
            git(repo,"worktree","add","--detach",str(true),pin)
            managed.symlink_to(true,target_is_directory=True)
        elif kind=="external":
            outside=outer/"explicit source"
            outside.mkdir()
            (outside/"tracked.txt").write_text("user development input\n")
            env["FIXTURE_PROTEUS_MODULES_SOURCE"]=str(outside)
        elif kind=="sibling":
            adjacent=outer/"fixture-sibling"
            adjacent.mkdir()
            (adjacent/"tracked.txt").write_text("user sibling input\n")

        try:
            with patch.dict(os.environ,env,clear=True):
                if kind=="nested-check":
                    ns["check_pin"](managed,branch_head)
                    value=None
                else:
                    value=ns["select_source"]("modules",offline=True)
        except SystemExit as error:
            assert not old and kind in ("nested-select","nested-check"),(variant,kind,str(error))
            assert "not a repository root" in str(error)
            assert git(repo,"symbolic-ref","--short","HEAD")=="user-work"
            assert git(repo,"rev-parse","HEAD")==branch_head
            assert (repo/"tracked.txt").read_text()=="current developer content\n"
            trace=tracepath.read_text()
            assert "git checkout" not in trace and "git fetch" not in trace,trace
        else:
            if kind=="nested-select":
                # It passed a totally empty nested directory as its own checkout,
                # and really checked out a different revision in the enclosing repo.
                assert old and value==(managed,pin)
                assert git(repo,"rev-parse","HEAD")==pin
                assert (repo/"tracked.txt").read_text()=="prior fixture content\n"
                assert "git checkout" in tracepath.read_text()
            elif kind=="nested-check":
                assert old and value is None
                assert git(repo,"rev-parse","HEAD")==branch_head
            elif kind in ("worktree","alias-worktree"):
                assert value==(managed,pin) and git(managed,"rev-parse","HEAD")==pin
                ns["check_pin"](*value)
                assert git(repo,"symbolic-ref","--short","HEAD")=="user-work"
                assert git(repo,"rev-parse","HEAD")==branch_head
            else:
                assert value==((outside if kind=="external" else adjacent),None)
                assert not tracepath.exists(),tracepath.read_text() if tracepath.exists() else ""
        print(variant,kind,"PASS",flush=True)

for kind in ("nested-select","nested-check","worktree","alias-worktree","external","sibling"):
    for variant,script in zip(("before","after"),sys.argv[1:3]):
        fixture(variant,Path(script).resolve(),kind)

