"""Linux. python3 compare.py OLD_PREFIX NEW_PREFIX --pairs 6. Local Pi workers, no live provider."""
import argparse
import json
import os
from pathlib import Path
import select
from statistics import median
import subprocess
import tempfile
from time import perf_counter_ns

SLOTS = {"w": ("workflow", "pi_loop"), "h": ("hook", "pi_compact"),
         "c": ("context", "pi_context"), "t": ("tool", "pi_tools")}
FEATURE = "hook_shared_context_messages_v1"


def binding(key):
    slot, module = SLOTS[key]
    return dict(slot=slot, module_id=module, contract_version="v1",
                composition="ordered_many" if key in "ht" else "select_one",
                module_config={"catalog_provider": "opencode-go"} if key in "wh" else {},
                host_features=[FEATURE] if key == 'h' else [])


def sample(pid):
    with Path(f"/proc/{pid}/smaps_rollup").open() as stream:
        return next(int(line.split()[1]) / 1024 for line in stream if line.startswith("Pss:"))


def run(prefix, root, mode, **extra):
    project = root / "project"
    env = dict(PATH=os.environ["PATH"], HOME=str(root / "home"),
               PI_CODING_AGENT_DIR=str(root / "agent"), TZ="UTC", LANG="C.UTF-8", **extra)
    frames = []
    start = perf_counter_ns()
    proc = subprocess.Popen([prefix / "bin/proteus-pi-module"], cwd=project, env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    def write(data):
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", **data}) + "\n")
        proc.stdin.flush()

    def call(method, params, key=None):
        ident = f"h:9:{len(frames)}"
        if key:
            slot, module = SLOTS[key]
            params = {"export": dict(slot=slot, module_id=module), "params": params,
                      "lineage": dict(root_invocation_id=ident, parent_invocation_id=None, depth=0)}
        write(dict(method=method, id=ident, params=params))
        while True:
            if not select.select([proc.stdout], [], [], 20)[0]:
                raise TimeoutError(method)
            row = proc.stdout.readline()
            if not row:
                raise RuntimeError(proc.stderr.read())
            frames.append(row)
            reply = json.loads(row)
            if reply["id"] == ident:
                if "error" in reply:
                    raise RuntimeError(reply["error"])
                return reply["result"]
            if key != "w" or reply.get("method") != "host.events.emit":
                raise RuntimeError(reply)
            # End the workflow at its first bound host callback; no model request.
            write(dict(id=reply["id"], error={"code": -32000, "message": "test host stop"}))

    try:
        manifest = call("initialize", dict(component_id="pi-runtime",
                        protocol_version="proteus.component/v1", exports=[binding(k) for k in mode]))
        ready = (perf_counter_ns() - start) / 1e6
        memory = sample(proc.pid)
        assert [e["slot"] for e in manifest["exports"]] == [SLOTS[k][0] for k in mode]
        for key in mode:
            if key == "w":
                resp = call("run", {"task": {}, "history": [],
                            "runtime": {"model_ref": {"model": "deepseek-v4.1-flash"}}}, key)
                assert resp["failure"]["message"] == "test host stop"
            if key == "c":
                resp = call("build", {"task": {"cwd": str(project)}}, key)
                assert [c["content"] for c in resp["result"]["chunks"]] == ["local-rule", "local-system"]
            if key == "h":
                inp = dict(request=dict(model=dict(model="deepseek-v4.1-flash")),
                           token_estimate=4, reason="pi_before_sampling",
                           messages=[{"role": "User", "parts": [{"payload": {"Text": {"text": "test"}}}]}])
                resp = call("hook.invoke", {"reuse_input_messages": True, "event": {
                    "event": "before_context", "input": inp, "output": {"messages": [], "changed": False}}}, key)
                assert resp == {"result": {"action": "continue"}}
            if key == "t":
                resp = call("list", None, key)
                assert [e["spec"]["name"] for e in resp["result"]] == ["read", "bash", "edit", "write"]
        done = (perf_counter_ns() - start) / 1e6
        after = sample(proc.pid)
        proc.stdin.close()
        if proc.wait(10) or proc.stdout.read():
            raise RuntimeError(proc.stderr.read())
        return frames, (ready, done, memory, after)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def prepare(root):
    for subdir in ["project/.git", "home", "agent"]:
        (root / subdir).mkdir(parents=True)
    (root / "project/AGENTS.md").write_text("local-rule", encoding="utf-8")
    (root / "agent/SYSTEM.md").write_text("local-system", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("prefixes", type=Path, nargs=2)
    parser.add_argument("--pairs", type=int, default=6)
    opt = parser.parse_args()
    if opt.pairs < 1:
        parser.error("positive pair count required")
    bins = [p.resolve() for p in opt.prefixes]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        prepare(root)
        for mode in ["h", "c", "w", "wcht"]:
            results = [[], []]
            for n in range(opt.pairs):
                pair = {}
                for i in (n % 2, 1 - n % 2):
                    pair[i], metrics = run(bins[i], root, mode)
                    results[i].append(metrics)
                assert pair[0] == pair[1], mode
            print(json.dumps(dict(mode=mode, frames=len(pair[0]), trials=results,
                  medians=[list(map(median, zip(*rows))) for rows in results],
                  lower=[sum(b[j] < a[j] for a,b in zip(*results)) for j in range(4)])), flush=True)
