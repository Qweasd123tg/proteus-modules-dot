"""Exercise a read-only observer over the real Node Hook/v8 process ABI."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

SOURCE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
DRIVER_SHA = "71d91fbd7248206b966c4d48213fc3399c223867a22ad2aa0f6e1b06242fe597"
FLOOR = 2**31
HERE = Path(__file__).resolve().parent

def sha(data):
    return hashlib.sha256(data).hexdigest()

def sha_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()

def command(argv, *, directory, env):
    return subprocess.run(argv, cwd=directory, env=env, capture_output=True, text=True, timeout=15, check=True).stdout

p = argparse.ArgumentParser(description=__doc__)
for name in ("core-source", "observer", "conformance", "node", "scratch"):
    p.add_argument("--" + name, type=Path, required=True)
a = p.parse_args()
r = a.scratch.absolute()
assert r.parent.is_dir() and not r.exists() and not r.is_symlink()
for where in (r.parent, Path("/tmp")):
    assert shutil.disk_usage(where).free > FLOOR
assert sha_file(a.conformance) == DRIVER_SHA, "CLI artifact must match this verification"
r.mkdir(mode=0o700)
files = {}
for name in ("worker.mjs", "hooks.mjs", "validation.mjs"):
    src = "examples/modules/hook-process/" + name
    git = ["git", "-C", str(a.core_source.resolve(strict=True))]
    data = subprocess.check_output(git + ["show", f"{SOURCE}:{src}"], timeout=10)
    blob = subprocess.check_output(git + ["rev-parse", f"{SOURCE}:{src}"], timeout=10).strip().decode()
    assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == blob
    files[name] = blob
    (r/name).write_bytes(data)
shutil.copyfile(a.observer.resolve(strict=True), r/"observe.mjs")
shutil.copyfile(HERE/"observe-probe.mjs", r/"observe-probe.mjs")
env = {key:str(r) for key in ("HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME")}
env.update(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8", TZ="UTC")
binding = {"slot":"hook","module_id":"example.observe","contract_version":"v8",
           "module_config":{"entry":str(r/"observe-probe.mjs")}}
node = a.node.resolve(strict=True)
payload = {"cwd":str(r),"conversation":None,
           "attribution":{"execution_id":"00000000-0000-4000-8000-000000000001","agent":None}}
started = {"event":"turn_started","task":{"text":"synthetic lifecycle event","cwd":str(r)},"history":[]}
settled = {"event":"turn_settled","status":"success","output":None,"error":None}
marker = r/"observed.txt"
reports = []
for i, event in enumerate((started, settled, started)):
    argv = [str(a.conformance.resolve(strict=True)), "--component-id", "example.observer",
            "--export", json.dumps(binding), "--probe-export", "hook/example.observe",
            "--probe-method", "hook.invoke", "--probe-params", json.dumps({**payload, "event": event}),
            "--", str(node), str(r/"worker.mjs")]
    output = json.loads(command(argv, directory=r, env=env))
    assert output["handshake"] == "success" and output["probe"]["terminal"] == "success", output
    assert output["probe"]["result"] == {"result":{"action":"continue"}}, output
    assert marker.read_text().splitlines() == ["turn_started"] * (1 if i <= 1 else 2)
    reports.append({"event":event["event"],"action":"continue","marker_lines":1 if i <= 1 else 2})
print(json.dumps({"source_commit":SOURCE,"driver_sha256":DRIVER_SHA,"files":files,
                  "observer_sha256":sha_file(r/"observe.mjs"),"node_version":command([str(node),"--version"],
                  directory=r,env=env).strip(),"node_sha256":sha_file(node),"cases":reports,
                  "parts_in_isolated_directory_only":True,"npm_install":False,
                  "app_core_or_installer_launched":False}, indent=2))
