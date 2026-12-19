"""Checks exact Desktop pin gate with local, synthetic Core commit revisions."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

authentic, changed, modules, desktop = map(lambda p:Path(p).resolve(),sys.argv[1:])
sys.path.insert(0,str(desktop))
from portable_modules import verify_hooks
from component_names import HOOK_LAUNCHERS
pin = modules / "sdk-pin.json"
original_pin = pin.read_bytes()
sdk_paths = list(json.loads(original_pin)["sha256"])
scope = "examples/modules/hook-process"
assert len(sdk_paths)==5
def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],stderr=subprocess.PIPE).decode().strip()
def rejected(root,name):
    try:
        verify_hooks(root,required=True)
    except SystemExit as exc:
        assert name in str(exc),exc
    else:
        raise AssertionError("invalid package passed the actual Desktop gate")

with tempfile.TemporaryDirectory(prefix="proteus committed pin ") as t:
    tmp=Path(t)
    core=tmp/"Core repository"; core.mkdir()
    git(core,"init","--quiet","--object-format=sha1")
    git(core,"config","user.name","Fixture")
    git(core,"config","user.email","fixture@example.invalid")
    sdk=core/scope
    sdk.mkdir(parents=True)
    for f in sdk_paths:
        shutil.copyfile(authentic/f,sdk/f)
    git(core,"add",".")
    git(core,"commit","-m","exact upstream input bytes for test")
    old=git(core,"rev-parse","HEAD")
    for f in ("command.mjs","hooks.mjs"):
        shutil.copyfile(changed/f,sdk/f)
    git(core,"add",".")
    git(core,"commit","-m","exact planned SDK change bytes for test")
    candidate=git(core,"rev-parse","HEAD")
    tree=git(core,"rev-parse","HEAD^{tree}")
    git(core,"tag","-a","fixture-tag","-m","not a commit argument")
    tag=git(core,"rev-parse","fixture-tag")
    # Add a committed symlink and an incomplete SDK as negative inputs.
    file=sdk/"ports.mjs"
    file.unlink()
    file.symlink_to("worker.mjs")
    git(core,"add",".")
    git(core,"commit","-m","symlink is not a file acceptable at the bundle gate")
    symlink=git(core,"rev-parse","HEAD")
    file.unlink()
    git(core,"add",".")
    git(core,"commit","-m","missing SDK file")
    missing=git(core,"rev-parse","HEAD")
    git(core,"checkout","--detach",candidate)
    (sdk/"hooks.mjs").write_text("dirty working tree must be ignored\n")
    git(core,"replace",candidate,old)
    def emit(ident,expected):
        call=subprocess.run([sys.executable,modules/"print-sdk-pin.py","--core",core,"--revision",ident],
                            capture_output=True,timeout=12)
        assert (call.returncode==0)==expected,(ident,call.stderr.decode())
        assert pin.read_bytes()==original_pin
        if not expected:
            assert call.stdout==b""
        return call.stdout

    portable=tmp/"portable"
    package=portable/"share/modules/claude-command-hooks"
    packaged_sdk=portable/"share/modules/hook-process"
    package.mkdir(parents=True)
    packaged_sdk.mkdir(parents=True)
    for name,entry in HOOK_LAUNCHERS.items():
        launcher=portable/"bin"/name
        launcher.parent.mkdir(parents=True,exist_ok=True)
        launcher.write_text("#!/bin/sh\n")
        launcher.chmod(0o755)
        f=portable/entry
        f.parent.mkdir(parents=True,exist_ok=True)
        if not f.exists():f.write_text("// file presence fixture\n")
    for name in ("LICENSE","src/entry.mjs"):
        f=package/name
        f.parent.mkdir(parents=True,exist_ok=True)
        if not f.exists():f.write_text("nonempty stand-in\n")
    (packaged_sdk/"LICENSE").write_text("nonempty stand-in\n")
    for f in sdk_paths:
        shutil.copyfile(authentic/f,packaged_sdk/f)
    target=package/"sdk-pin.json"
    target.write_bytes(original_pin)
    verify_hooks(portable,required=True)
    for f in ("command.mjs","hooks.mjs"):
        shutil.copyfile(changed/f,packaged_sdk/f)
    rejected(portable,"Portable hook SDK pin mismatch")
    output=emit(candidate,True)
    new=json.loads(output)
    assert new["revision"]==candidate and new["sha256"]!=json.loads(original_pin)["sha256"]
    target.write_bytes(output)
    verify_hooks(portable,required=True)
    (packaged_sdk/"worker.mjs").write_text("// deliberate disposable drift\n")
    rejected(portable,"pin mismatch: worker.mjs")
    for invalid in ("HEAD",candidate[:8],"0"*40,tree,tag,symlink,missing):
        emit(invalid,False)
    assert pin.read_bytes()==original_pin
print("Desktop verify_hooks: authentic stock accepted, staged SDK drift refused, exact commit candidate accepted, drift still refused; seven bad revisions rejected")
