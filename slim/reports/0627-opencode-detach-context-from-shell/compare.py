"""Linux: python3 compare.py BEFORE_PREFIX AFTER_PREFIX [--pairs 8]. No model or shell execution."""
import argparse
import json
import os
from pathlib import Path
import select
from statistics import median
import subprocess
import tempfile
from time import perf_counter_ns, sleep


def sample(pid):
    with Path(f"/proc/{pid}/smaps_rollup").open() as stream:
        return next(int(line.split()[1]) / 1024 for line in stream if line.startswith("Pss:"))


def run(binary, project, home, mode):
    env = {
        "PATH": os.environ["PATH"], "HOME": str(home), "TMPDIR": str(home / "tmp"),
        "OPENCODE_TEST_HOME": str(home), "PROTEUS_OPENCODE_RUNTIME_DIR": str(home / "runtime"),
        "XDG_STATE_HOME": str(home / "state"), "XDG_CONFIG_HOME": str(home / "config"),
        "XDG_DATA_HOME": str(home / "data"), "TZ": "UTC", "LC_ALL": "C.UTF-8",
    }
    slots = [("context", "opencode_context", "select_one")]
    if mode == "stock-exports":
        slots = [("workflow", "opencode_loop", "select_one"), *slots,
                 ("hook", "opencode_prompt", "ordered_many"), ("hook", "opencode_compact", "ordered_many")]
    if mode != "context":
        slots.append(("tool", "opencode_tools", "ordered_many"))
    exports = [dict(slot=s, module_id=m, composition=c, contract_version="v1",
                    module_config={}, host_features=[]) for s, m, c in slots]
    frames = []
    start = perf_counter_ns()
    proc = subprocess.Popen([binary], cwd=project, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def call(method, params):
        ident = f"h:137:{len(frames)}"
        if method != "initialize":
            slot, name, _ = next(s for s in slots if s[0] == ("context" if method == "build" else "tool"))
            params = {"export": dict(slot=slot, module_id=name), "params": params,
                      "lineage": dict(root_invocation_id=ident, parent_invocation_id=None, depth=0)}
        row = dict(jsonrpc="2.0", method=method, id=ident, params=params)
        proc.stdin.write(json.dumps(row, ensure_ascii=False) + "\n")
        proc.stdin.flush()
        if not select.select([proc.stdout], [], [], 30)[0]:
            raise TimeoutError(method)
        frame = proc.stdout.readline()
        frames.append(frame)
        reply = json.loads(frame)
        if reply["id"] != ident or "error" in reply:
            raise RuntimeError(reply)
        return reply["result"]

    try:
        call("initialize", dict(component_id="synthetic-context",
                                protocol_version="proteus.component/v1", exports=exports))
        ack = (perf_counter_ns() - start) / 1e6
        initial = sample(proc.pid)
        chunks = call("build", {"task": {"cwd": str(project / "nested")}})["result"]["chunks"]
        built = (perf_counter_ns() - start) / 1e6
        pss = sample(proc.pid)
        sleep(0.35)
        later = sample(proc.pid)
        if not (len(chunks) == 1 and "nested-rule" in chunks[0]["content"] and "root-rule" in chunks[0]["content"]):
            raise ValueError("expected both instruction files")
        if mode != "context":
            listing = call("list", None)["result"]
            if not any(x["spec"]["name"] == "shell" and x["spec"]["safety"] == "RunsCommands" for x in listing):
                raise ValueError("expected the shell tool in the mixed profile")
        proc.stdin.close()
        if proc.wait(15) or proc.stdout.read():
            raise RuntimeError(proc.stderr.read())
        return frames, (ack, built, initial, pss, later)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("prefixes", type=Path, nargs=2)
    cli.add_argument("--pairs", type=int, default=8)
    args = cli.parse_args()
    if args.pairs < 1:
        cli.error("--pairs must be positive")
    bins = [p.resolve() / "bin" / "proteus-opencode-module" for p in args.prefixes]
    with tempfile.TemporaryDirectory() as folder:
        home, project = Path(folder) / "home", Path(folder) / "project"
        (home / "tmp").mkdir(parents=True)
        (project / ".git").mkdir(parents=True)
        (project / "nested").mkdir()
        (project / "AGENTS.md").write_text("root-rule\n", encoding="utf-8")
        (project / "nested/AGENTS.md").write_text("nested-rule\n", encoding="utf-8")
        for binary in bins:
            run(binary, project, home, "context")
        for mode in ["context", "context + tools", "stock-exports"]:
            count = args.pairs if mode == "context" else max(1, args.pairs // 2)
            rows = [[], []]
            for trial in range(count):
                runs = {i: run(bins[i], project, home, mode)
                        for i in ((1, 0) if trial % 2 else (0, 1))}
                if runs[0][0] != runs[1][0]:
                    raise ValueError("different output; check the date and environment")
                for i in (0, 1):
                    rows[i].append(runs[i][1])
            print(mode, count, "pairs")
            for label, columns in zip(("initialize ms", "build ms", "initial MiB", "build MiB", "+350 ms MiB"),
                                      zip(*(zip(*side) for side in rows))):
                print(f"{label:>15} {median(columns[0]):8.2f} -> {median(columns[1]):8.2f}")
