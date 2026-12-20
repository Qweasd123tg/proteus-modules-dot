"""Exec exact builder and a real benign subprocess at its Cargo boundary."""
import argparse
import os
import pathlib
import subprocess
import sys

def args():
    p = argparse.ArgumentParser()
    p.add_argument("before")
    p.add_argument("after")
    return p.parse_args()

wrapper = r"""
import os, pathlib, subprocess, sys, types
path, scenario, emitter = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.modules["sources"] = types.SimpleNamespace(
    ROOT=pathlib.Path.cwd(),
    resolve=lambda name: (_ for _ in ()).throw(AssertionError("unexpected source lookup")))
real_popen = subprocess.Popen
def cargo_command(argv, **kwargs):
    assert argv[:3] == ["cargo", "build", "--locked"]
    assert argv[3:5] == ["--manifest-path", str(pathlib.Path.cwd() / "Cargo.toml")]
    assert argv[5:9] == ["--profile","dev","-p","proteus-core"]
    assert argv[-3:] == ["--bin","proteus","--message-format=json-render-diagnostics"]
    assert kwargs["cwd"] == pathlib.Path.cwd() and kwargs.get("encoding") in ("utf-8", None)
    return real_popen([sys.executable, "-B", "-c", emitter, scenario], **kwargs)
subprocess.Popen = cargo_command
sys.argv[:] = [str(path), "--host"]
exec(compile(path.read_text(), str(path), "exec"), {"__name__":"__main__", "__file__":str(path)})
"""
emitter = r"""
import json, os, sys
case = sys.argv[1]
def emit(r): print(json.dumps(r),flush=True)
if case in {"mixed","nonzero","text_only"}:
    print("Using local wrapper — пример",flush=True)
    print("",flush=True)
if case == "malformed":
    print(' {"reason":', flush=True)
    raise SystemExit(0)
if case == "text_only":
    raise SystemExit(0)
if case == "nonzero":
    emit({"reason":"build-finished","success":False})
    raise SystemExit(101)
emit({"reason":"compiler-message","message":{"rendered":"warning: ordinary build diagnostic\n"}})
artifact = {"reason":"compiler-artifact","target":{"name":"proteus","kind":["bin"]},
    "manifest_path":"crates/proteus-core/Cargo.toml","profile":{"test":False},
    "executable":sys.executable}
if case == "wrong_manifest": artifact["manifest_path"]="another/Cargo.toml"
if case == "nonfile": artifact["executable"]=os.getcwd()
if case == "indented":
    print(" \t"+json.dumps(artifact), flush=True)
else:
    emit(artifact)
if case == "duplicate_artifact": emit(artifact)
if case == "mixed": print("proc-macro: instrumentation ready",flush=True)
if case != "missing_finish": emit({"reason":"build-finished","success":True})
if case == "duplicate_finish": emit({"reason":"build-finished","success":True})
"""

def run(path, case):
    return subprocess.run([sys.executable, "-B", "-c", wrapper, path, case, emitter],
        text=True, encoding="utf-8", capture_output=True, timeout=4,
        env=dict(os.environ,PYTHONIOENCODING="utf-8"))

args = args()
for trial in range(3):
    for case in ("pure", "mixed", "indented", "malformed", "nonzero",
                  "text_only", "wrong_manifest", "duplicate_artifact", "nonfile",
                  "missing_finish", "duplicate_finish"):
        before, after = run(args.before,case),run(args.after,case)
        if case == "mixed":
            assert before.returncode == 1 and "JSONDecodeError" in before.stderr, before
            assert after.returncode == 0 and after.stdout == sys.executable+"\n", after
            assert after.stderr == ("Using local wrapper — пример\n\n"
                "warning: ordinary build diagnostic\nproc-macro: instrumentation ready\n"), after
        elif case in {"pure","indented"}:
            assert before.returncode == after.returncode == 0, (before,after)
            assert before.stdout == after.stdout == sys.executable+"\n", (before,after)
            assert before.stderr == after.stderr == "warning: ordinary build diagnostic\n", (before,after)
        elif case == "nonzero":
            assert before.returncode == 1 and "JSONDecodeError" in before.stderr, before
            assert after.returncode == 101 and not after.stdout, after
            assert after.stderr == "Using local wrapper — пример\n\n", after
        elif case == "malformed":
            assert before.returncode == after.returncode == 1, (before,after)
            assert not before.stdout and not after.stdout, (before,after)
            assert "JSONDecodeError" in before.stderr and "JSONDecodeError" in after.stderr, (before,after)
        else:
            assert before.returncode == after.returncode == 1, (before,after)
            assert not before.stdout and not after.stdout, (before,after)
            assert "did not report a successful build with one existing proteus executable" in after.stderr
            if case != "text_only":
                assert before.stderr == after.stderr, (before,after)
    print("11 before / fixed build subprocess pairs passed")
