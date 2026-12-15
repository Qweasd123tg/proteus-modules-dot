"""A/B the real installer; all build/runtime children and homes are synthetic."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import importlib.util
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

DATE = "20400102T030405Z"
WRAP = r'''
import json
import os
from pathlib import Path
import sys
name = Path(sys.argv[0]).name
args = sys.argv[1:]
root = Path(os.environ["LAB_ROOT"]).resolve()
trail = root / "commands.jsonl"
prior = [json.loads(x) for x in trail.read_text().splitlines()] if trail.exists() else []
index = 1 + sum(row[0] == name for row in prior)
with trail.open("a") as f:
    f.write(json.dumps((name, index, args)) + "\n")
paths = [Path(arg) for arg in args if not arg.startswith("-")]
assert all(path.is_absolute() and path.parent.resolve().is_relative_to(root) for path in paths)
prefix = name.upper()
if os.environ.get(f"FAIL_{prefix}") == str(index):
    raise SystemExit((60 if name == "rm" else 70) + index)
if os.environ.get("SEED") == "1" and name == "rm":
    if index == 1:
        for path in paths:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text("stale staging file")
    if index == 2:
        [path] = paths
        path.mkdir(exist_ok=True, parents=True)
        (path/"stale").write_text("stale child")
if name == "mv":
    style = os.environ.get("STYLE")
    if args and args[0] == "-Tf" and style in ("none", "bsd"):
        raise SystemExit(77)
    if args[:2] == ["-h", "-f"] and style == "none":
        raise SystemExit(78)
    if args[:2] == ["-h", "-f"] and style == "bsd":
        args = ["-Tf", *args[2:]]
program = os.environ[f"REAL_{prefix}"]
os.execv(program, [program, *args])
'''

PAUSE = r'''
import os, time
from pathlib import Path
root = Path(os.environ["LAB_ROOT"])
(root/"signal-ready").write_text("waiting")
deadline = time.monotonic()+7
while not (root/"signal-release").exists():
    if time.monotonic() >= deadline:
        raise SystemExit(85)
    time.sleep(0.015)
'''

def load(root):
    with tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="scope-", suffix=" ü") as tmp:
        tmp = Path(tmp)
        spec = importlib.util.spec_from_file_location("installer_stock_fixture",
                                                     root / "scripts/test_install_staging.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.tempfile.tempdir = str(tmp)
        try:
            yield module
        finally:
            module.tempfile.tempdir = None

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def execute(mod, shell, spec):
    t = mod.InstallStagingTests()
    t.setUp()
    try:
        root = t.root
        env = {k:v for k,v in t.env.items()
               if k in ("PROTEUS_BIN_DIR","PROTEUS_HOME","PROTEUS_CONFIG_HOME",
                        "PROTEUS_MODULES_SOURCE","CARGO_TARGET_DIR","INSTALL_TRACE")}
        env.update({
            "HOME":str(root/"home"), "PATH":str(t.commands)+":/usr/bin:/bin",
            "TMPDIR":str(root), "LANG":"C.UTF-8", "LC_ALL":"C.UTF-8",
            "LAB_ROOT":str(root), "REAL_RM":shutil.which("rm"),
            "REAL_MV":shutil.which("mv"), "PYTHONDONTWRITEBYTECODE":"1",
        })
        env.update(spec.get("env",{}))
        orig = t.runtime / "current"
        state = spec.get("current","existing")
        if state != "existing":
            orig.unlink()
            if state == "dangling":
                orig.symlink_to("releases/absent")
        expected_link = {"existing":"releases/previous", "missing": None,
                         "dangling":"releases/absent"}[state]
        current_check = (
            "assert (current.is_symlink(), os.readlink(current) if current.is_symlink() else None)"
            f" == ({expected_link is not None!r}, {expected_link!r}), 'published before runtimes'"
        )
        for rel in ("tool/pi-tools/install.py", "workflow/opencode-runtime/install.py"):
            p = Path(t.env["PROTEUS_MODULES_SOURCE"])/rel
            before = p.read_text()
            old = "assert current.resolve().name=='previous', 'published before runtime installation'"
            assert before.count(old)==1
            p.write_text(before.replace(old,current_check))
        for name in ("rm","mv"):
            mod.executable(t.commands/name, f"#!{sys.executable}\n" + WRAP)
        mod.executable(t.commands/"date", f"#!/bin/sh\nprintf '%s\\n' '{DATE}'\n")
        if spec.get("signal"):
            script = Path(t.env["PROTEUS_MODULES_SOURCE"])/"tool/pi-tools/install.py"
            script.write_text(script.read_text()+PAUSE)
        # Existing user content should be untouched, even on a successful install.
        config = root/"config/configs/codex.config.toml"
        config.parent.mkdir(parents=True)
        config.write_text("# user-owned profile preserved\n")
        commands = [shell,str(mod.INSTALL)]
        proc = subprocess.Popen(commands,cwd=root,env=env,stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,text=True,start_new_session=True)
        try:
            if sig := spec.get("signal"):
                deadline=time.monotonic()+6
                while not (root/"signal-ready").exists():
                    if proc.poll() is not None or time.monotonic()>=deadline:
                        raise AssertionError(f"installer did not reach the staging barrier: {spec}")
                    time.sleep(0.01)
                proc.send_signal(sig)
                (root/"signal-release").write_text("continue")
            stdout,stderr = proc.communicate(timeout=12)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait(timeout=3)

        assert config.read_text()=="# user-owned profile preserved\n"
        assert proc.returncode==spec["status"],(spec,proc.returncode,stdout,stderr)
        if spec["name"].startswith("builder/"):
            assert "returned non-zero exit status 17" in stderr
        audit=root/"commands.jsonl"
        audit_rows=[json.loads(s) for s in audit.read_text().splitlines()] if audit.exists() else []
        cleaned=[r[1] for r in audit_rows if r[0]=="rm"]
        assert cleaned==list(range(1,spec["rm"]+1)),(spec,audit_rows)
        if cleaned:
            first=[r for r in audit_rows if r[0]=="rm"][0]
            args=first[2]
            assert args==["-f",str(root/"bin"/f"proteus.tmp.{proc.pid}"),
                          str(root/"bin"/f"proteus-model-pack-module.tmp.{proc.pid}"),
                          str(t.runtime/f".current.{proc.pid}")], first
        if spec.get("published",False):
            assert orig.is_symlink() and os.readlink(orig)==f"releases/{DATE}-{proc.pid}"
            assert (orig/"proteus").is_file()
        else:
            if state=="missing":
                assert not orig.exists() and not orig.is_symlink()
            elif state=="dangling":
                assert orig.is_symlink() and os.readlink(orig)=="releases/absent"
            else:
                assert orig.is_symlink() and os.readlink(orig)=="releases/previous"
        if spec.get("signal"):
            assert proc.returncode==128+spec["signal"] and ".tmp." not in " ".join(x.name for x in t.runtime.iterdir())
        before_runtime=t.runtime/"releases/previous/sentinel"
        assert before_runtime.read_text()=="previous release"

        def normalize(data):
            data=data.replace(str(root),"<root>").replace(str(mod.ROOT),"<source>")
            data=data.replace(f"{DATE}-{proc.pid}","<release>")
            return data.replace(f".tmp.{proc.pid}","<shim-tmp>").replace(f".current.{proc.pid}","<pointer-tmp>")

        snapshot={}
        for d in (t.runtime,root/"bin",root/"config"):
            if not d.exists():
                continue
            for f in sorted([d,*d.rglob("*")]):
                mode=stat.S_IMODE(f.lstat().st_mode)
                key=normalize(str(f.relative_to(root)))
                if f.is_symlink():
                    content=("symlink",normalize(os.readlink(f)))
                elif f.is_dir():
                    content=("dir",)
                else:
                    content=("file",digest(f),f.stat().st_size)
                snapshot[key]=(mode,content)
        raw={"case":spec["name"],"stdout":stdout,"stderr":stderr,"returncode":proc.returncode,
             "commands":audit_rows,"snapshot":snapshot,
             "workers": [json.loads(row) for row in t.trace.read_text().splitlines()] if t.trace.exists() else []}
        return normalize(json.dumps(raw,ensure_ascii=False,sort_keys=True,separators=(",",":")))
    finally:
        t.doCleanups()

def cases():
    for current in ("existing","missing","dangling"):
        for seed in (False,True):
            yield dict(name=f"normal/{current}/{seed}",current=current,status=0,
                       published=True, rm=3,env={"SEED":str(int(seed))})
    for i in (1,2):
        yield dict(name=f"before-trap/rm{i}",status=60+i,rm=i,env={"FAIL_RM":str(i)})
    for runtime in ("pi","opencode"):
        for i in (0,3,4,5):
            yield dict(name=f"builder/{runtime}/rm{i}",status=1,rm=5,
                       env={"FAIL_RUNTIME":runtime,"FAIL_RM":str(i)})
    yield dict(name="release-move",status=71,rm=5,env={"FAIL_MV":"1"})
    for n in (3,4):
        yield dict(name=f"shim-move/{n}",status=70+n,rm=4,published=True,env={"FAIL_MV":str(n)})
    for state in ("existing","dangling","missing"):
        expected={"existing":1,"dangling":1,"missing":72}[state]
        style="none" if state!="missing" else "gnu"
        yield dict(name=f"link-refused/{state}",current=state,status=expected,
                   rm=5,env={"STYLE":style,"FAIL_MV":"2"})
    yield dict(name="bsd-syntax-fixture",status=0,rm=3,published=True,env={"STYLE":"bsd"})
    for sig in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT):
        yield dict(name=f"interruption/{sig.name}",status=128+sig,rm=5,signal=sig)

def main():
    root=Path(sys.argv[1]).resolve()
    shells=sys.argv[2:] or ["/bin/sh"]
    count=0
    for suite in load(root):
        for shell in shells:
            for case in cases():
                selection=os.environ.get("PROBE_CASE")
                if selection is None or case["name"]==selection:
                    print(shell,execute(suite,shell,case),flush=True)
                    count+=1
    assert count
    print(f"cases={count}", file=sys.stderr)

if __name__=="__main__":
    main()
