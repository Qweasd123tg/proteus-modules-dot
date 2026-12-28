#!/usr/bin/env python3
"""Run the pinned Core's native HTTP bench, with native direct stdio workers and no IPC meter."""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import tempfile
from types import SimpleNamespace

sys.dont_write_bytecode = True

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--core-tree", type=Path, required=True)
p.add_argument("--stock", type=Path, required=True)
p.add_argument("--candidate", type=Path)
p.add_argument("--stock-modules", type=Path, required=True)
p.add_argument("--candidate-modules", type=Path)
p.add_argument("--work-dir", type=Path)
p.add_argument("--out", type=Path, required=True)
p.add_argument("--blocks", type=int, default=1)
p.add_argument("--steps", type=int, default=3)
p.add_argument("--size", type=float, default=.5)
p.add_argument("--mixed", action="store_true")
p.add_argument("--idle", action="store_true")
p.add_argument("--history-rows", type=int, choices=(5000, 50000))
p.add_argument("--settle-ms", type=int, choices=(0, 2000), default=0)
p.add_argument("--capture-provider", action="store_true", help="capture sanitized synthetic provider request only")
a = p.parse_args()
if a.out.exists() or min(a.blocks, a.steps) < 1 or a.size <= 0:
    p.error("choose a fresh output path and positive block/step/size")
sys.path.insert(0, str(a.core_tree.resolve(strict=True) / "scripts"))
import history_bench as b

# The original meter needs an ancillary AF_UNIX/SCM_RIGHTS channel.
# This scenario instead uses the production direct subprocess profile;
# sampled metrics deliberately omit IPC traffic.
_saved_profile = b.profile

def direct_profile(paths, wire, port):
    profile = _saved_profile(paths, wire, port)
    for key, entry in profile["components"].items():
        entry["command"] = str(paths[key])
        entry["args"] = []
    return profile

class NoIpcMeter:
    address = None

    def snapshot(self):
        return Counter()

@contextmanager
def direct_backend(paths, root, env, workspace, session, model):
    with b.core(paths, root, env, workspace, session, NoIpcMeter(), model.server_port) as server:
        yield server

b.profile = direct_profile
b.backend = direct_backend

def tree_by_parent(pid):
    seen = set()
    edges = {}
    for path in Path("/proc").iterdir():
        if not path.name.isdecimal():
            continue
        try:
            stat = (path / "stat").read_text().rsplit(")", 1)[1].split()
            edges.setdefault(int(stat[1]), []).append(int(path.name))
        except (OSError, IndexError, ValueError):
            continue
    todo = [pid]
    while todo:
        here = todo.pop()
        if here in seen:
            continue
        seen.add(here)
        yield Path("/proc") / str(here)
        todo.extend(edges.get(here, ()))

def direct_interval(before, after, _ignored_counter, elapsed):
    pre, post = before["processes"], after["processes"]
    if pre.keys() != post.keys() or any(pre[k]["exe"] != post[k]["exe"] for k in pre):
        raise ValueError("worker set changed during measured step")
    def delta(key):
        return sum(post[k][key] - pre[k][key] for k in post)
    # Internal zero placeholders permit reuse of the official summary helper.
    # These fields are stripped before writing any report.
    return dict(after, wire_bytes={}, ipc_bytes=0, storage_other_rchar=0,
                step_ms=round(elapsed * 1000, 3), read_bytes=delta("read_bytes"),
                cpu_ms=1000 * delta("cpu_ticks") / os.sysconf("SC_CLK_TCK"))

_sample = b.probe.sample
def sampled_tree(pid):
    result = _sample(pid)
    for child, record in result["processes"].items():
        rollup = b.probe.counters(Path("/proc") / child / "smaps_rollup")
        record["pss_anon_kib"] = rollup["Pss_Anon"]
    result["pss_anon_kib"] = sum(row["pss_anon_kib"] for row in result["processes"].values())
    return result

b.probe.tree = tree_by_parent
b.probe.interval = direct_interval
b.probe.sample = sampled_tree
from builtins import print as _print
def fixture_print(*parts, **kwargs):
    _print(*(part.replace(", 0 B IPC,", ", IPC not measured,") if isinstance(part, str) else part
             for part in parts), **kwargs)
b.print = fixture_print

def without_ipc(value):
    if isinstance(value, dict):
        return {k: without_ipc(v) for k, v in value.items() if k not in ("wire_bytes", "ipc_bytes", "storage_other_rchar")}
    if isinstance(value, list):
        return [without_ipc(v) for v in value]
    return value


@contextmanager
def history_backend(paths, root, env, workspace, session, model):
    # Same argv and profile as history_bench.core. Add a sampler before the
    # ready frame to include cold startup; elapsed time excludes the ready snapshot.
    token = b.uid()
    cfg = root / "bench.json"
    meter = NoIpcMeter()
    cfg.write_bytes(b.encoded(direct_profile(paths, meter, model.server_port)))
    argv = [paths["core"], "--config", cfg, "--cwd", workspace, "--resume-session", session,
            "server", "http", "--port", "0", "--token", token, "--ready-stdout"]
    start = time.monotonic()
    proc = subprocess.Popen(argv, cwd=workspace, stdout=subprocess.PIPE, env=env, start_new_session=True)
    stops = threading.Event()
    points = []
    def startup_sampler():
        while not stops.is_set():
            try:
                snap = b.probe.sample(proc.pid)
                points.append((snap["pss_kib"], snap["pss_anon_kib"]))
            except (OSError, RuntimeError, KeyError):
                pass
            stops.wait(.025)
    watcher = threading.Thread(target=startup_sampler, daemon=True)
    watcher.start()
    try:
        try:
            line = b.read_core_ready(proc.stdout)
            ms = 1000 * (time.monotonic() - start)
        finally:
            stops.set()
            watcher.join()
        opened = dict(startup_resume_ms=ms, **b.probe.sample(proc.pid))
        server = b.Server(proc.pid, json.loads(line)["origin"], token, meter, opened)
        yield server, points
        server.post("/shutdown")
        b.require(proc.wait(timeout=30) == 0, "Core shutdown failed")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdout.close()

def history_case(root, paths, size, rows, settle_ms):
    workspace = root / "work"
    workspace.mkdir()
    env = b.environment(root, paths["core"].parent)
    descriptor, _folder, _ids, records, info = b.seed(
        paths["storage"], env, workspace, int(size * b.MIB), False, rows - 65
    )
    b.require(info["seed_rows"] == rows, "wrong seed row count")
    address = descriptor["local_path"]
    endpoint = "/history/page?" + urllib.parse.urlencode({"session_dir": address, "limit": 50})
    opens = []
    for _ in range(2):
        # No model runs in the history scenario. Advertise an unused loopback
        # listener so the same fixture model profile is accepted at startup.
        with b.ThreadingHTTPServer(("127.0.0.1", 0), b.FakeModel) as model:
            model.arrivals, model.answers = b.queue.Queue(), b.queue.Queue()
            thread = threading.Thread(target=model.serve_forever, daemon=True)
            thread.start()
            try:
                with history_backend(paths, root, env, workspace, address, model) as (server, startup_points):
                    stop = threading.Event()
                    samples = []
                    def sample_request():
                        while not stop.is_set():
                            try:
                                snap = server.sample()
                                samples.append((snap["pss_kib"], snap["pss_anon_kib"]))
                            except (OSError, RuntimeError, KeyError):
                                pass
                            stop.wait(.025)
                    watcher = threading.Thread(target=sample_request, daemon=True)
                    watcher.start()
                    t = time.monotonic()
                    req = urllib.request.Request(server.origin + endpoint,
                                                 headers={"Authorization": "Bearer " + server.token})
                    try:
                        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=90) as reply:
                            raw = reply.read()
                        ms = 1000 * (time.monotonic() - t)
                    finally:
                        stop.set()
                        watcher.join()
                    page = json.loads(raw)
                    expected = [f"{b.HIDDEN}tail-{i:05d}:".ljust(64, "t") for i in range(rows - 115, rows - 65)]
                    b.require(page["total"] == rows and page["start"] == rows - 50
                              and [msg["text"] for msg in page["messages"]] == expected,
                              "history count/order/content changed")
                    done = server.sample()
                    samples.extend((p["pss_kib"], p["pss_anon_kib"]) for p in (server.opened, done))
                    settled = None
                    if settle_ms:
                        time.sleep(settle_ms / 1000)
                        settled = server.sample()
                    opens.append(dict(ready=server.opened, last=done, settled=settled, query_ms=ms, query_bytes=len(raw),
                                      pss_sample_max_kib=max(p for p, _ in samples + startup_points),
                                      anon_sample_max_kib=max(p for _, p in samples + startup_points),
                                      query_sample_count=len(samples)-2, startup_sample_count=len(startup_points)))
            finally:
                model.shutdown()
                thread.join()
    from history_bench_seed import Storage
    with Storage(paths["storage"], env, workspace) as storage:
        storage.initialize()
        snap = storage.execute("open_snapshot", session=descriptor["session"])["snapshot"]
        b.require(snap["revision"]["session_seq"] == records[-1][0], "journal length changed while reading")
        for seq, sha in records:
            page = storage.execute("read_records", snapshot=snap, after_seq=seq-1, limit=1)["page"]
            b.require(len(page["records"]) == 1 and b.digest(b.encoded(page["records"][0])) == sha,
                      "journal data changed while reading")
    return dict(rows=rows, opens=opens, journal_records_verified=len(records))

def paths(core, modules):
    ps = {key: modules / f"proteus-{spec[0]}-module" for key, spec in b.MODULES.items()}
    return {key: path.resolve(strict=True) for key, path in dict(ps, core=core).items()}

def digests(table):
    out = {}
    for key, path in table.items():
        with path.open("rb") as src:
            out[key] = hashlib.file_digest(src, "sha256").hexdigest()
    return out

variants = {"A": paths(a.stock, a.stock_modules)}
if a.candidate:
    variants["B"] = paths(a.candidate, a.candidate_modules or a.stock_modules)
args = SimpleNamespace(output=b.RESULT, steps=a.steps, mixed=a.mixed, display_tail=0, no_idle=not a.idle)
roles = ["A", "A2", "B"] if a.candidate else ["A"]
rng = random.Random(800)
report = dict(status="incomplete", scope="native headless Core+Modules, process-tree phase samples, not continuous peak; direct stdio, IPC bytes not measured",
              sources=str(a.core_tree.resolve()), seed_mib=a.size, mixed=a.mixed, steps=a.steps, idle=a.idle, history_rows=a.history_rows, settle_ms=a.settle_ms,
              binary_sha256={role: digests(table) for role, table in variants.items()}, trials=[])
b.save(a.out, report)
for block in range(a.blocks):
    order = rng.sample(roles, k=len(roles))
    original_visible = b.visible
    for role in order:
        print(f"{block + 1}/{a.blocks}: {role}", file=sys.stderr, flush=True)
        if a.capture_provider:
            def capture(data, *args):
                result = original_visible(data, *args)
                raw = json.loads(data)
                for key in ("thread_id", "turn_id", "session_id"):
                    raw.get("client_metadata", {}).pop(key, None)
                if raw.get("prompt_cache_key", "").startswith("proteus:session:"):
                    raw.pop("prompt_cache_key")
                result["synthetic_provider_request"] = raw
                return result
            b.visible = capture
        with tempfile.TemporaryDirectory(prefix="p800-", dir=a.work_dir) as work:
            table = variants["A" if role == "A2" else role]
            metrics = (history_case(Path(work).resolve(), table, a.size, a.history_rows, a.settle_ms)
                       if a.history_rows else b.run_case(Path(work).resolve(), table, args, a.size))
        report["trials"].append(dict(block=block, role=role, metrics=without_ipc(metrics)))
        b.save(a.out, report)
if {role: digests(table) for role, table in variants.items()} != report["binary_sha256"]:
    raise RuntimeError("one or more input binaries changed during the measurement")
report["status"] = "complete"
b.save(a.out, report)
