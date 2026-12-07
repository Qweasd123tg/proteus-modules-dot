"""Standalone P5 witness: stock hook SDK on a configured native Core fake-model chat.

python3 -B verify.py CORE_SRC CORE_BIN REFERENCE_BIN STORAGE_BIN [--inspect-only]
No public Core/Modules code edit. Run with TMPDIR pointing at a disposable filesystem.
"""
import argparse, json, os, shlex, shutil, subprocess, tempfile, tomllib
from pathlib import Path as P

p = argparse.ArgumentParser()
for name in ("src", "core", "reference", "storage"):
    p.add_argument(name, type=lambda s: P(s).resolve(strict=True))
p.add_argument("--inspect-only", action="store_true")
a = p.parse_args()
template = tomllib.loads((a.src / "examples/configs/proteus.one-component.example.toml").read_text())
worker = a.src / "examples/modules/hook-process/worker.mjs"
node = shutil.which("node")
if node is None or not worker.is_file():
    raise SystemExit("stock hook SDK and node are required")
entry = P(__file__).with_name("settled.mjs").resolve(strict=True)
name = "sample.settled"
outcomes = []

with tempfile.TemporaryDirectory(prefix="proteus-observer-") as td:
    for enabled in (False, True):
        base = P(td) / ("on" if enabled else "off")
        base.mkdir()
        # Test-only tapping of the diagnostic channel. The sample itself just writes stderr.
        marker = base / "worker.log"
        launcher = base / "observer"
        launcher.write_text("#!/bin/sh\nexec " + shlex.join([node, str(worker)]) + " 2>>" + shlex.quote(str(marker)) + "\n")
        launcher.chmod(0o700)
        cfg = json.loads(json.dumps(template))
        cfg.pop("instructions", None)
        cfg["components"]["reference-agent"]["command"] = str(a.reference)
        cfg["components"]["session-storage"]["command"] = str(a.storage)
        # Keep stock hooks, config and permission policy identical in both runs.
        if enabled:
            cfg["modules"]["hooks"].append(name)
            cfg["modules"]["hook_events"] = {name: ["turn_settled"]}
            cfg["components"]["sample-observer"] = {"command": str(launcher), "exports": {"hook": {name: {}}}}
            cfg["module_config"]["hook"][name] = {"entry": str(entry)}
        config_file = base / "config.json"
        config_file.write_text(json.dumps(cfg))
        env = {"HOME": str(base), "XDG_CONFIG_HOME": str(base), "XDG_STATE_HOME": str(base),
               "XDG_CACHE_HOME": str(base), "TMPDIR": str(base), "PATH": os.defpath,
               "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1", "NODE_DISABLE_COMPILE_CACHE": "1"}
        cmd = [str(a.core), "--config", str(config_file), "--cwd", str(base)]
        def run(*args):
            r = subprocess.run(cmd + list(args), cwd=base, env=env, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=45)
            if r.returncode:
                raise RuntimeError(r.stderr[-1600:] or r.stdout[-1600:])
            return r.stdout
        plan_text = run("inspect", "plan", "--format", "json")
        plan = json.loads(plan_text)
        owners = [c["id"] for c in plan["components"] for ex in c["exports"]
                  if ex["slot"] == "hook" and ex["module_id"] == name]
        if plan["hooks"].count(name) != int(enabled) or owners != (["sample-observer"] if enabled else []) or marker.exists():
            raise AssertionError("inspect plan did not select expected component without running it")
        if a.inspect_only:
            continue
        answer = run("--new-session", "ordinary synthetic greeting")
        lines = marker.read_text().splitlines() if marker.exists() else []
        if lines != (["settled-observer: success"] if enabled else []):
            raise AssertionError(f"unexpected observer output {lines!r}")
        sentinel = next((ln for ln in answer.splitlines() if "Fake final answer." in ln), None)
        if sentinel is None:
            raise AssertionError(f"missing fake-model answer: {answer[-500:]!r}")
        outcomes.append(answer)
if not a.inspect_only and outcomes[0] != outcomes[1]:
    raise AssertionError("observer changed fake answer")
print("PASS: installed config off/on, no worker on inspect" if a.inspect_only else
      "PASS: two native CLI turns, identical fake answer, terminal observer off=0/on=1")
