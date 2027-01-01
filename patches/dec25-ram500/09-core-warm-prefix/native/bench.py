#!/usr/bin/env python3
"""Headless native Core #09 gate, using production HTTP, workflow and worker paths."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import platform
import queue
import re
import secrets
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import threading
import time
from urllib.parse import urlencode, urlsplit

CORE = "ae27db25edd2b7282f78f883093789c5dda95d36"
MODULES = "2d8220093ce7c48328e663cfd858d8e7a21ae3dc"
PATCH = "d1b622a97ad0c95d45b1f7e3429094bea778191266d79a569009666cb1bbb587"
HERE = Path(__file__).resolve().parent
SYNTH = "SYNTHETIC_WARM_PREFIX_LIVE_"
OLD = "SYNTHETIC_OLD_TAIL_v1"
NEW = "SYNTHETIC_OLD_TAIL_v2"
MODEL = {"provider": "fake", "model": "fake-tool-model"}
MEM = ("pss_anon_kib", "pss_file_kib", "pss_shmem_kib", "pss_kib", "rss_kib", "swap_pss_kib")
STEP = 0.020
MAX_SWEEP_GAP = 0.080
MAX_RESPONSE = 64 * 1024 * 1024
MAX_EVENT = 4 * 1024 * 1024
TIMEOUT = 120
sys.dont_write_bytecode = True


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()



def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


def env(root, capture="plain"):
    env = {"PATH": os.defpath, "LANG": "C.UTF-8", "TZ": "UTC",
           "PYTHONDONTWRITEBYTECODE": "1"}
    for key, d in (
        ("HOME", "home"), ("PROTEUS_CONFIG_HOME", "config"), ("PROTEUS_HOME", "data"),
        ("XDG_CONFIG_HOME", "xdg-config"), ("XDG_DATA_HOME", "xdg-data"),
        ("XDG_CACHE_HOME", "xdg-cache"), ("XDG_STATE_HOME", "xdg-state"),
        ("XDG_RUNTIME_DIR", "xdg-runtime"), ("TMPDIR", "tmp"),
    ):
        path = root / d
        path.mkdir(mode=0o700, parents=True, exist_ok=False)
        env[key] = str(path)
    if capture == "prove":
        env["PROTEUS_HISTORY_TRACE"] = "1"
        env["PROTEUS_MODEL_REQUEST_TRACE"] = "full"
    return env


def stock_inputs(a):
    def git(*argv):
        return subprocess.check_output(["git", "-C", str(a.core_source), *argv], text=True).strip()
    require(git("rev-parse", "HEAD") == CORE, "unexpected Core scripts revision")
    require(not git("status", "--porcelain", "--untracked-files=all", "--", "examples", "Cargo.lock"),
            "fixture helper or Core lock differs from pinned Git tree")
    files = {k: getattr(a, k) for k in ("before", "after", "reference", "storage", "seeder", "patch")}
    sig = {k: sha(p) for k, p in files.items()}
    require(sig["before"] != sig["after"] and sig["patch"] == PATCH, "bad exact pair or patch")
    receipt = json.loads(a.receipt.read_text())
    expect = {
        "schema": "proteus/09-native-release-pair/1", "profile": "release",
        "target": "x86_64-unknown-linux-gnu", "core_git_sha": CORE,
        "modules_git_sha": MODULES, "cargo_lock_sha256": sha(a.core_source / "Cargo.lock"),
        "verified_only_patch_diff": True, "binary_and_patch_sha256": sig,
    }
    require(all(receipt.get(k) == v for k, v in expect.items()) and
            receipt.get("rustc_vv", "").startswith("rustc 1.100.1 ") and
            isinstance(receipt.get("identical_build_flags"), list) and
            isinstance(receipt.get("identical_features"), list), "incomplete or mismatched exact release receipt")
    for k in sorted(set(files) - {"patch"}):
        p = files[k]
        with p.open("rb") as f:
            require(f.read(4) == b"\x7fELF" and os.access(p, os.X_OK), "all workers and Core must be native executables")
    return sig


def tree_hashes(root):
    rows = {}
    for f in sorted(root.rglob("*")):
        require(not f.is_symlink(), "fixture may not contain symlink")
        if f.is_file():
            rows[f.relative_to(root).as_posix()] = {"sha256": sha(f), "bytes": f.stat().st_size}
        else:
            require(f.is_dir(), "fixture may contain only files and directories")
    return rows


def anchor_manifest(a, sig, small, need_second):
    pairs = 4 if small else a.pairs_in_history
    root = a.fixtures
    manifest = root / "case.json"
    tags = ("A", "B") if need_second else ("A",)
    active, frozen = root / "active", root / "frozen"
    spec = {"schema": "conversation-same-locator/1", "core": CORE, "modules": MODULES,
            "pairs": pairs, "peers": list(tags), "seeder": sig["seeder"], "storage": sig["storage"]}
    if manifest.exists():
        data = json.loads(manifest.read_text())
        require(not active.exists() and data["spec"] == spec and
                data["workspace"] == tree_hashes(root / "workspace") and
                data["locator_inventory"] == tree_hashes(frozen),
                "immutable fixture provenance or active locator changed")
        return data
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    workspace = root / "workspace"
    workspace.mkdir()
    active.mkdir()
    (workspace / "AGENTS.md").write_text("Synthetic local performance fixture only.\n")
    data = {"spec": spec, "sessions": []}
    for tag in tags:
        payload = "\n".join(
            [SYNTH + tag + "_BEGIN"] + [f"row {i:02}: known synthetic marker" for i in range(24)]
            + [SYNTH + tag + "_END"]
        ) + "\n"
        (workspace / f"payload-{tag}.txt").write_text(payload)
        seed = root / ("setup-" + tag)
        e = env(seed / "isolation")
        e["PROTEUS_TEST_SESSION_STORAGE_MODULE"] = str(a.storage)
        p = subprocess.run([str(a.seeder), str(active), str(workspace), str(pairs)],
                           env=e, cwd=workspace, capture_output=True, check=False, timeout=TIMEOUT)
        (seed / "setup.stderr.log").write_bytes(p.stderr)
        (seed / "setup.stdout.json").write_bytes(p.stdout)
        require(p.returncode == 0, f"typed fixture seeder failed: {p.stderr[-4096:].decode(errors='replace')}")
        info = json.loads(p.stdout)
        path = Path(info["session_dir"]).resolve(strict=True)
        require(path.is_relative_to(active / "sessions") and path.joinpath("session.json").is_file()
                and info["canonical_validation"] == "passed" and info["rows"] == 2 * pairs + 2
                and info["pairs"] == pairs and info["old_tail"] == OLD, "typed fixture verification failed")
        info.update(tag=tag, relative=path.relative_to(active).as_posix())
        del info["session_dir"]
        data["sessions"].append(info)
    require(len({x["session_id"] for x in data["sessions"]}) == len(tags), "sessions must have distinct UUIDs")
    # Conversation binds the owner ledger (a sibling file) to the full
    # canonical locator. Restore the entire synthetic root to its *original*
    # path for each arm, never edit or bypass the ledger to relocate it.
    data["workspace"] = tree_hashes(workspace)
    data["locator_inventory"] = tree_hashes(active)
    active.rename(frozen)
    dump(manifest, data)
    return data


def synth_profile(stock_profile, a, workload):
    stop = workload.startswith("two-")
    # Delay only the Stop controls. Fake streams whitespace-separated text.
    base = stock_profile(a.reference, 90 if stop else 1, a.storage)
    for old, new in [('session_storage = "jsonl"', 'session_storage = "conversation"'),
                     ('exports.session_storage.jsonl', 'exports.session_storage.conversation')]:
        require(base.count(old) == 1, "stock profile storage location changed")
        base = base.replace(old, new)
    if workload == "late":
        require(base.count("hooks = []") == 1, "stock profile hook location changed")
        base = base.replace('hooks = []', 'hooks = ["lab.warm_prefix"]') + f'''
[modules.hook_events]
"lab.warm_prefix" = ["before_model"]
[components.lab-warm-prefix]
command = {json.dumps(sys.executable)}
args = {json.dumps(["-B", str(HERE / "late_hook.py"), str(a.core_source / "examples/modules")])}
[components.lab-warm-prefix.exports.hook."lab.warm_prefix"]
'''
    return base


class HTTP:
    def __init__(self, port, token):
        self.port, self.headers = port, {"Authorization": "Bearer " + token}

    def connect(self, seconds=TIMEOUT):
        return HTTPConnection("127.0.0.1", self.port, timeout=seconds)

    def rpc(self, path, obj=None):
        with self.request(path, obj) as r:
            body = r.read(MAX_RESPONSE + 1)
            require(len(body) <= MAX_RESPONSE, "oversized diagnostic HTTP response")
            return json.loads(body)

    @contextmanager
    def request(self, path, obj=None):
        c = self.connect()
        try:
            headers = self.headers if obj is None else self.headers | {"Content-Type": "application/json"}
            c.request("GET" if obj is None else "POST", path,
                      None if obj is None else json.dumps(obj).encode(), headers)
            with c.getresponse() as r:
                if r.status != 200:
                    raise RuntimeError(f"{path.partition('?')[0]} HTTP {r.status}: "
                                       + r.read(4096).decode(errors="replace"))
                yield r
        finally:
            c.close()

    def call(self, path, id, **params):
        r = self.rpc(path, {"id": id, **params})
        require(r.get("type") == "response" and r.get("id") == id and r.get("ok") is True,
                f"invalid or failed {path.partition('?')[0]} receipt: {r.get('error')}")
        return r.get("output")


class Watch:
    """One continuously drained SSE stream per addressed session."""
    def __init__(self, http, item):
        self.http, self.item = http, item
        self.events = queue.Queue(maxsize=4096)
        self.stop = threading.Event()
        self.sock = None
        self.stream = None
        self.root = None
        self.ready = None
        self.active_turn = None
        self.prompt = f"read_file payload-{item['tag']}.txt"
        self.run = "prefix-" + item["tag"]
        self.marks = {}
        self.prepared = 0
        self.output = None
        self.settlement = None
        self.stop_requested_ns = None
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        c = self.http.connect()
        try:
            c.request("GET", address("/events", self.item), headers=self.http.headers)
            self.sock = c.sock
            with c.getresponse() as r:
                require(r.status == 200 and r.getheader("Content-Type") == "text/event-stream",
                        "addressed SSE failed to attach")
                while not self.stop.is_set():
                    line = r.readline(MAX_EVENT + 1)
                    require(line.endswith(b"\n") and len(line) <= MAX_EVENT,
                            "truncated, oversized or disconnected SSE line")
                    if not line.startswith(b"data: "):
                        continue
                    stamp = time.monotonic_ns()
                    f = json.loads(line[6:])
                    require(f.get("type") == "event", "SSE returned a terminal transport error")
                    self.events.put_nowait((stamp, f["event"]))
        except Exception as e:
            if not self.stop.is_set():
                # Full queue also fails instead of making a lagged observation look like success.
                try:
                    self.events.put_nowait((0, e))
                except queue.Full:
                    self.overflow = True
        finally:
            c.close()

    def close(self):
        self.stop.set()
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.thread.join(timeout=2)
        require(not self.thread.is_alive(), "SSE observer did not close")

    def mark(self, k, at, unique=False):
        require(not unique or k not in self.marks, f"repeated {k} in addressed session")
        self.marks.setdefault(k, at)

    def event(self, at, e):
        if isinstance(e, Exception):
            raise RuntimeError("addressed SSE failed") from e
        kind = e["type"]
        if kind in ("error", "shutdown", "event_stream_lagged",
                    "approval_requested", "user_input_requested"):
            raise RuntimeError(f"unexpected addressed SSE {kind}")
        if kind == "session_snapshot":
            s = e["snapshot"]
            require(s["session_id"] == self.item["session_id"] and s["stream_id"] and
                    self.stream in (None, s["stream_id"]), "wrong addressed SSE session or reincarnation")
            self.stream = s["stream_id"]
            root = s.get("root_thread_id")
            if root:
                require(self.root in (None, root), "different live root")
                self.root = root
            if not self.marks.get("submit") and s["transcript"]:
                self.ready = any(row.get("message_id") == self.item["anchor_id"] and row.get("text") == OLD
                                 for row in s["transcript"])
            if "submit" in self.marks:
                self.observe_execution(at, s["execution"])
        elif kind == "user_message_submitted":
            require("submit" in self.marks and e["text"] == self.prompt and e["images"] == [],
                    "wrong addressed prompt echo")
            self.mark("user_echo", at, unique=True)
        elif kind == "runtime":
            self.runtime(at, e["envelope"])
        elif kind == "execution_updated" and "submit" in self.marks:
            self.observe_execution(at, e["execution"])
        elif kind == "turn_output":
            require(self.active_turn and marker(self.item["tag"], "END") in e["output"]["text"],
                    "wrong final response or result from another session")
            require(self.output is None, "more than one terminal output")
            self.output = e["output"]["text"]
            self.mark("output", at, unique=True)

    def runtime(self, at, env):
        require(env["session_id"] == self.item["session_id"] and env["schema_version"] == 2,
                "runtime event from another session or protocol")
        event = env["event"]
        if not isinstance(event, dict):
            return
        (name, payload), = event.items()
        if name == "TurnStarted":
            require("submit" in self.marks and env["thread_id"] and env["turn_id"] and
                    self.root in (None, env["thread_id"]), "unexpected/subagent turn or lost addressed root")
            self.root, self.active_turn = env["thread_id"], env["turn_id"]
            self.mark("turn_started", at, unique=True)
        elif self.active_turn is None or env["turn_id"] != self.active_turn or env["thread_id"] != self.root:
            return
        if name == "ModelRequestPrepared":
            require(payload["model"] == MODEL, "fixture used nonlocal/unexpected model")
            self.prepared += 1
            self.mark(f"prepared_{self.prepared}", at, unique=True)
        elif name == "ToolFinished":
            result = payload["result"]
            require(result["ok"] and marker(self.item["tag"], "END") in result["output"],
                    "live read_file returned wrong synthetic payload")
            self.mark("tool_finished", at, unique=True)
        elif name == "AssistantTextDelta" and payload["text"].strip():
            self.mark("first_text", at)
        elif name == "HistoryCompactionCompleted":
            r = payload["report"]
            require(not r["changed"] and r["input_messages"] == r["output_messages"] and
                    not r.get("user_message_replacements"), "compaction changed the seeded workload")
        elif name == "HistoryCompactionFailed" or name.startswith("Subagent"):
            raise RuntimeError("unexpected compaction failure or subagent")
        elif name == "Error" and self.stop_requested_ns is None:
            raise RuntimeError("runtime signaled an unexpected error")

    def observe_execution(self, at, e):
        if e.get("active"):
            require(e["active"]["run_id"] == self.run, "wrong addressed active run")
        last = e.get("last") or {}
        if e.get("active") is None and last.get("run_id") == self.run:
            self.settlement = last["status"]
            self.mark("settled", at)

    def await_(self, check, wait=TIMEOUT):
        deadline = time.monotonic() + wait
        while not check():
            require(not getattr(self, "overflow", False), "SSE observer queue overflow")
            at, e = self.events.get(timeout=max(0.001, deadline - time.monotonic()))
            self.event(at, e)
            require(time.monotonic() < deadline, "SSE phase deadline elapsed")

    def submit(self):
        self.mark("submit", time.monotonic_ns(), unique=True)
        r = self.http.call("/send-async", self.run, session_dir=self.item["session_dir"],
                           text=self.prompt, images=[], options={})
        require(r["run_id"] == self.run and r["accepted"] and not r["queued"], "first run not admitted")
        self.mark("ack", time.monotonic_ns(), unique=True)

    def cancel(self):
        self.stop_requested_ns = time.monotonic_ns()
        self.mark("cancel", self.stop_requested_ns, unique=True)
        self.http.call(address("/cancel", self.item), "stop-" + self.run, target_id=self.run)
        self.mark("cancel_ack", time.monotonic_ns(), unique=True)

    def finish(self, expected):
        self.await_(lambda: self.settlement and (self.output is not None or self.settlement != "success"))
        require(self.settlement == expected and self.active_turn and "tool_finished" in self.marks and
                "ack" in self.marks and "user_echo" in self.marks, "invalid, cold or unproved turn settlement")
        if expected == "success":
            require(self.prepared == 2 and "first_text" in self.marks and self.output and
                    self.output.startswith("Fake final answer after tool result:"),
                    "did not finish one seed and one warm stock model request")
        else:
            require(self.output is None and self.prepared in (1, 2), "canceled run emitted terminal output or extra work")


def marker(tag, phase):
    return SYNTH + tag + "_" + phase


def address(path, item, **params):
    return path + "?" + urlencode({"session_dir": item["session_dir"], **params})


def part_text(row):
    return [p["payload"].get("Text", {}).get("text") for p in row["parts"]]


def get_shape(http, watch, proof):
    """After the measurement window: verified journal, not count of rendered rows."""
    item = watch.item
    view = http.rpc(address("/analysis", item, turn_id=watch.active_turn))
    chosen = view["selected"]
    require(view["session_id"] == item["session_id"] and chosen["turn_id"] == watch.active_turn,
            "wrong durable observation")
    require([x["status"] for x in view["turns"] if x["turn_id"] == watch.active_turn] == [watch.settlement],
            "durable journal does not agree with live settlement")
    steps = [s["data"] for s in chosen["steps"]]
    require(not any(x["kind"] == "compaction" and (x["report"]["changed"] or
                    x["report"]["input_messages"] != x["report"]["output_messages"]) for x in steps),
            "model context was compacted")
    tools = [s for s in steps if s["kind"] == "tool"]
    require(len(tools) == 1 and tools[0]["call"]["name"] == "read_file" and
            tools[0]["call"]["args"] == {"path": f"payload-{item['tag']}.txt"} and
            tools[0]["result"]["ok"] and marker(item["tag"], "END") in tools[0]["result"]["output"],
            "wrong durable tool call/result")
    model = [s for s in steps if s["kind"] == "model"]
    minimum = 1 if watch.settlement == "canceled" else 2
    require(minimum <= len(model) <= 2, "missing, duplicated or extra durable model invocation")
    shapes, histories = [], []
    for s in model:
        r = s["request"]
        require(r["model"] == MODEL and r["operation"] == "Complete" and s["origin"] == "direct",
                "not an ordinary local model request")
        meta = (r["metadata"] or {}).get("proteus/model_request_summary", {})
        rows = r["messages"]
        n = len(rows) if rows else meta.get("message_count")
        require(type(n) is int and n >= item["rows"] + 1, "seed not present in model projection")
        if proof:
            require(rows and not meta, "diagnostic requires full physical model rows")
            ids = [m["id"] for m in rows]
            require(len(set(ids)) == n and item["anchor_id"] in ids, "bad projected row identity")
            for kind in ("ToolCall", "ToolResult"):
                field = "call" if kind == "ToolCall" else "result"
                key = "id" if kind == "ToolCall" else "call_id"
                prefix_ids = [
                    p["payload"][kind][field][key]
                    for row in rows for p in row["parts"] if kind in p["payload"]
                    if p["payload"][kind][field][key].startswith("seed-read-file-")
                ]
                require(prefix_ids == [f"seed-read-file-{i:05}" for i in range(item["pairs"])],
                        "folded, reordered, masked or omitted seed tool history")
            histories.append(rows)
        shapes.append({"rows": n, "request_bytes_if_summarized": meta.get("encoded_request_bytes"),
                       "finish": (s["response"] or {}).get("finish_reason")})
    require(shapes[0]["finish"] == "ToolCalls", "seed call did not yield one stock tool request")
    if watch.settlement == "success":
        require(shapes[-1]["finish"] == "Stop", "warm completion has wrong finish reason")
    n = shapes[0]["rows"]
    if len(shapes) == 2:
        require(1 <= shapes[1]["rows"] - n <= 8, "not a small suffix over seeded request")
    if proof and len(histories) == 2:
        before, after = histories
        diffs = [i for i, (old, new) in enumerate(zip(before, after)) if old != new]
        old_anchor = next(i for i, r in enumerate(before) if r["id"] == item["anchor_id"])
        if watch.workload == "late":
            require(diffs == [old_anchor] and old_anchor >= len(before) - 8 and
                    part_text(before[old_anchor]) == [OLD] and part_text(after[old_anchor]) == [NEW] and
                    before[old_anchor]["id"] == after[old_anchor]["id"] and
                    before[old_anchor]["parts"][0]["part_id"] != after[old_anchor]["parts"][0]["part_id"],
                    "late hook is not exactly one old carried row with a legal new part")
        else:
            require(not diffs, "second projected history is not an exact warm append")
    # Tool rows may be folded in the display; a canonical row count is
    # not a valid display cursor. The old last text remains in the live tail.
    latest = http.rpc(address("/history/page", item))
    require(any(row["message_id"] == item["anchor_id"] and row["text"] == OLD
                for row in latest["messages"]), "persistent display lost or rewrote old tail")
    return shapes


def verify_durable(a, item, workspace, root):
    # New process, after stopping measurement and gracefully shutting down
    # the subject Core. Conversation is not a legacy journal.jsonl file;
    # compare canonical typed records and rows rather than a physical byte prefix.
    e = env(root / "isolation")
    e["PROTEUS_TEST_SESSION_STORAGE_MODULE"] = str(a.storage)
    p = subprocess.run([str(a.seeder), "--verify", item["session_dir"], str(workspace),
                        str(item["seed_records"]), str(item["rows"])], env=e, cwd=workspace,
                       capture_output=True, check=False, timeout=TIMEOUT)
    (root / "verify.stderr.log").write_bytes(p.stderr)
    require(p.returncode == 0, "typed cold durability check failed")
    data = json.loads(p.stdout)
    require(all(data[k] == item[k] for k in
                ("session_id", "seed_records", "seed_records_sha256", "seed_rows_sha256"))
            and data["rows"] >= item["rows"] and data["records"] > item["seed_records"]
            and data["canonical_validation"] == "passed", "old typed history or journal changed")
    return data


def trace_summary(path, workload):
    out = []
    for s in path.read_text(errors="replace").splitlines():
        if not s.startswith("[proteus-history] "):
            continue
        fields = dict(t.split("=", 1) for t in s.split()[1:])
        if (fields["method"], fields["direction"], fields["kind"], fields["stage"]) != (
            "stream", "out", "request", "queued"
        ):
            continue
        out.append({k: fields[k] for k in
                    ("payload_bytes", "wire_bytes", "mode", "base_hit", "fallback",
                     "queue", "queue_limit_bytes")})
    if workload in ("ordinary", "late"):
        require(len(out) == 2 and out[0]["base_hit"] == "0" and out[1]["base_hit"] == "1"
                and out[1]["mode"] == "ref" and
                int(out[1]["wire_bytes"]) * 8 < int(out[1]["payload_bytes"]),
                "negotiated warm ref not observed at the genuine writer")
    elif workload == "small":
        require(len(out) == 2 and all(row["base_hit"] == "0" for row in out), "small control was not plain")
    else:
        require(3 <= len(out) <= 4, "did not observe expected two-client stream traffic")
    return out


class Census:
    def __init__(self, tree, run):
        self.tree = tree
        self.path = run / "samples.jsonl"
        self.stop = threading.Event()
        self.samples = []
        self.error = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        try:
            with self.path.open("w") as f:
                while not self.stop.is_set():
                    x = self.tree.sample("native_09")
                    row = {**{k: x[k] for k in MEM},
                           "start_ns": x["monotonic_ns"],
                           "end_ns": x["monotonic_ns"] + round(x["scan_duration_seconds"] * 1e9),
                           "root_live": any(p["pid"] == self.tree.root and p["state"] not in "ZXx" for p in x["processes"]),
                           "number": x["process_count"],
                           "complete": not x["memory_incomplete_pids"] and not x["memory_unobserved_owned"],
                           "groups": {k: {m: row[m] for m in (*MEM, "process_count")} for k, row in x["groups"].items()}}
                    self.samples.append(row)
                    f.write(json.dumps(row, allow_nan=False) + "\n")
                    f.flush()
                    self.stop.wait(max(0, STEP - (time.monotonic_ns() - row["start_ns"]) / 1e9))
        except Exception as e:
            self.error = e

    def close(self):
        self.stop.set()
        self.thread.join(timeout=3)
        require(not self.thread.is_alive() and self.error is None, "tree census failed")

    def data(self, start, end):
        partial = [s for s in self.samples if s["end_ns"] >= start and s["start_ns"] <= end]
        valid = [s for s in partial if s["start_ns"] >= start and s["end_ns"] <= end and
                 s["complete"] and s["root_live"] and all(s[k] is not None for k in MEM)]
        gap = max((b - a for a, b in zip(
            [start] + [s["end_ns"] for s in valid],
            [s["start_ns"] for s in valid] + [end],
        )), default=end - start)
        enough = len(valid) >= 3 and gap <= MAX_SWEEP_GAP * 1e9
        return {"complete_sweeps": len(valid), "max_observation_gap_ms": gap / 1e6,
                "spanning_or_incomplete": len(partial) - len(valid), "observed_scope_ok": enough,
                "maxima_kib": {k: max(s[k] for s in valid) for k in MEM} if enough else None,
                "median_kib": {k: statistics.median(s[k] for s in valid) for k in MEM} if enough else None,
                "coincident_anon_peak": max(valid, key=lambda s: s["pss_anon_kib"]) if enough else None}


def launch(a, executable, run, cfg, sessions, workspace, tree_type, abort_group, proc_stat):
    token = secrets.token_urlsafe(24)
    cmd = [str(executable), "--config", str(cfg), "--cwd", str(workspace),
           "--resume-session", sessions[0]["session_dir"],
           "server", "http", "--host", "127.0.0.1", "--port", "0",
           "--token", token, "--ready-stdout"]
    runtime_env = env(run / "env", a.capture)
    result = {"scope": "headless native Core and worker tree, no Desktop", "workload": a.workload}
    watched, census = [], None
    with (run / "core.stderr.log").open("w") as err:
        launched = time.monotonic_ns()
        p = subprocess.Popen(cmd, cwd=workspace, env=runtime_env, stdout=subprocess.PIPE,
                             stderr=err, start_new_session=True, text=True)
        q = queue.Queue(maxsize=2)

        def drain():
            reported = False
            for s in p.stdout:
                if not s.startswith("{"):
                    continue
                try:
                    e = json.loads(s)
                except ValueError:
                    continue
                if e.get("type") == "http_ready":
                    q.put_nowait(e["origin"])
                    reported = True
            if not reported:
                q.put_nowait(None)

        drainer = threading.Thread(target=drain, daemon=True)
        drainer.start()
        exited = False
        try:
            def classify(row):
                if row.get("exe") == str(a.reference):
                    return "reference"
                if row.get("exe") == str(a.storage):
                    return "storage"
                return "other"
            tree = tree_type(p.pid, root_group="backend", classifier=classify)
            if a.capture == "memory":
                census = Census(tree, run)
            where = q.get(timeout=TIMEOUT)
            require(where, "Core exited before ready: " +
                    (run / "core.stderr.log").read_text(errors="replace")[-3000:])
            url = urlsplit(where)
            require(url.scheme == "http" and url.netloc == f"127.0.0.1:{url.port}" and url.port and
                    not (url.path or url.query or url.fragment), "server bound outside isolated loopback")
            http = HTTP(url.port, token)
            require(http.rpc("/health")["ok"] is True, "Core not healthy")
            ready = time.monotonic_ns()
            for item in sessions:
                if watched:
                    opened = http.call("/resume", "resume-" + item["tag"], session_dir=item["session_dir"])
                    require(opened["session_dir"] == item["session_dir"], "wrong secondary session opened")
                watch = Watch(http, item)
                watch.workload = a.workload
                watched.append(watch)
                watch.await_(lambda: watch.ready)
            if len(watched) == 1:
                first = watched[0]
                first.submit()
                first.finish("success")
            else:
                first, second = watched
                require(first.stream != second.stream and first.item["session_id"] != second.item["session_id"],
                        "two clients accidentally share a session")
                # B is already inside its slow, warm model response when A starts.
                # This makes overlapping active turns checkable without sleeps or guesses.
                second.submit()
                second.await_(lambda: "first_text" in second.marks or second.settlement)
                require("first_text" in second.marks and second.settlement is None,
                        "B did not start streaming its warm request")
                first.submit()
                gate = "tool_finished" if a.workload == "two-prepare-stop" else "first_text"
                first.await_(lambda: gate in first.marks or first.settlement)
                require(gate in first.marks and first.settlement is None, "A was not active at the Stop control gate")
                first.cancel()
                first.finish("canceled")
                second.finish("success")
                require(second.marks["first_text"] < first.marks["cancel"] < second.marks["settled"],
                        "B did not actually overlap A at Stop")
                result["cancel_checkpoint"] = gate
                result["cancel_vs_second_prepare"] = (
                    "preparing_or_earlier" if first.marks["cancel"] <= first.marks.get("prepared_2", sys.maxsize)
                    else "second_prepared_already_observed"
                )
            settled = max(max(w.marks.get("output", 0), w.marks["settled"]) for w in watched)
            if a.capture == "memory":
                # Explicit quiet late idle window, before /analysis builds large diagnostic payloads.
                time.sleep(max(0, 10 - (time.monotonic_ns() - settled) / 1e9))
                census.close()
            if a.capture in ("timing", "memory"):
                result["readiness_ms"] = (ready - launched) / 1e6
                result["phases"] = {}
                for w in watched:
                    m = w.marks
                    spans = {
                        "submit_to_seed_and_tool": (m["submit"], m["tool_finished"]),
                        "submit_to_settled": (m["submit"], max(m["settled"], m.get("output", 0))),
                    }
                    if "first_text" in m:
                        spans["tool_to_first_text"] = (m["tool_finished"], m["first_text"])
                        spans["submit_to_first_text"] = (m["submit"], m["first_text"])
                    if "cancel" in m:
                        spans["stop_to_ack"] = (m["cancel"], m["cancel_ack"])
                        spans["stop_to_settled"] = (m["cancel"], m["settled"])
                    result["phases"][w.item["tag"]] = {}
                    for name, (start, end) in spans.items():
                        require(start <= end, "phase markers out of order")
                        result["phases"][w.item["tag"]][name] = {"ms": (end - start) / 1e6,
                            "memory": census.data(start, end) if census else None}
                if census:
                    result["whole_workload_memory"] = census.data(launched, settled)
                    result["settled_idle_5_to_10s"] = census.data(settled + 5*10**9, settled + 10*10**9)
            result["journal_checked"] = [get_shape(http, w, a.capture == "prove") for w in watched]
            result["final_text_sha256"] = [
                hashlib.sha256(w.output.encode()).hexdigest() if w.output else None for w in watched
            ]
            for w in watched:
                w.close()
            require(http.rpc("/shutdown", {}).get("ok") is True, "graceful shutdown failed")
            require(p.wait(timeout=15) == 0, "Core exited abnormally")
            exited = True
            # Validate already-observed descendants only, using PID generation.
            for pid, ticks in tree.owned.items():
                if pid == tree.root:
                    continue
                try:
                    observed = proc_stat(tree.proc / str(pid))
                except (OSError, ValueError, IndexError):
                    continue
                require(observed["start_ticks"] != ticks or observed["state"] in "ZXx",
                        "observed owned worker survived Core shutdown")
        finally:
            if census and census.thread.is_alive():
                census.close()
            for watch in watched:
                if watch.thread.is_alive():
                    watch.close()
            if not exited and p.returncode is None:
                abort_group(p)
            p.stdout.close()
            drainer.join(timeout=2)
    if a.capture == "prove":
        result["wire"] = trace_summary(run / "core.stderr.log", a.workload)
    return result


def find_performance_hint(a, sig, seed, profile):
    if a.capture not in ("memory", "timing"):
        return None
    require(a.proof is not None, "A/B timing or memory needs a separate source/wire proof")
    p = json.loads(a.proof.read_text())
    required = {
        "capture": "prove", "workload": a.workload, "spec": seed["spec"],
        "inputs_sha256": sig, "fixture_sha256": sha(a.fixtures / "case.json"),
        "profile_sha256": hashlib.sha256(profile.encode()).hexdigest(),
        "runner_sha256": sha(Path(__file__)), "late_hook_sha256": sha(HERE / "late_hook.py"),
    }
    require(all(p.get(k) == v for k, v in required.items()) and p.get("finished"),
            "functional proof does not match exact artifacts, profile or fixture")
    return sha(a.proof)


def outcome_summary(rows):
    # No automatic RAM acceptance: retain comparable arm counts, raw deltas and quantiles.
    out = {}
    for name in ("AA", "AB"):
        selected = [r for r in rows if r["block"] == name]
        result = {}
        for metric in ("peak_anon_kib", "cold_anon_kib", "warm_anon_kib", "idle_anon_kib",
                       "warm_first_ms", "turn_ms", "stop_settle_ms"):
            pairs = {}
            for r in selected:
                p = r["phases"] or {}
                whole, idle = r["whole_workload_memory"], r["settled_idle_5_to_10s"]
                cold = p.get("A", {}).get("submit_to_seed_and_tool", {}).get("memory")
                warm = p.get("A", {}).get("tool_to_first_text", {}).get("memory")
                y = {
                    "peak_anon_kib": ((whole or {}).get("maxima_kib") or {}).get("pss_anon_kib"),
                    "cold_anon_kib": ((cold or {}).get("maxima_kib") or {}).get("pss_anon_kib"),
                    "warm_anon_kib": ((warm or {}).get("maxima_kib") or {}).get("pss_anon_kib"),
                    "idle_anon_kib": ((idle or {}).get("median_kib") or {}).get("pss_anon_kib"),
                    "warm_first_ms": p.get("A", {}).get("tool_to_first_text", {}).get("ms"),
                    "turn_ms": p.get("A", {}).get("submit_to_settled", {}).get("ms"),
                    "stop_settle_ms": p.get("A", {}).get("stop_to_settled", {}).get("ms"),
                }[metric]
                if y is not None:
                    pairs.setdefault(r["pair"], {})[r["slot"]] = y
            valid = [p for _, p in sorted(pairs.items()) if p.keys() == {0, 1}]
            delta = [p[1] - p[0] for p in valid]
            result[metric] = {"valid_pairs": len(delta), "expected_pairs": len(selected) // 2,
                "median_paired_delta": statistics.median(delta) if delta else None,
                "sample_delta_range": [min(delta), max(delta)] if delta else None,
                "A_p95": p95([p[0] for p in valid]), "other_p95": p95([p[1] for p in valid])}
        out[name] = result
    return out


def p95(x):
    # Nearest-rank sample statistic, not an estimated bound; suppress tiny pilots.
    if len(x) < 20:
        return None
    index = (95 * len(x) + 99) // 100 - 1
    return sorted(x)[index]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("core-source", "before", "after", "reference", "storage", "seeder",
              "patch", "receipt", "fixtures", "out", "lock"):
        p.add_argument("--" + k, required=True, type=Path)
    p.add_argument("--proof", type=Path)
    p.add_argument("--capture", choices=("prove", "memory", "timing"), default="prove")
    p.add_argument("--workload", choices=("ordinary", "late", "small", "two-stop", "two-prepare-stop"),
                   default="ordinary")
    p.add_argument("--pairs-in-history", type=int, default=4000, choices=range(100, 4001), metavar="100..4000")
    p.add_argument("--repeats", type=int, default=6, choices=range(1, 41), metavar="1..40")
    a = p.parse_args()
    for k, v in vars(a).items():
        if isinstance(v, Path):
            setattr(a, k, v.resolve(strict=k not in ("fixtures", "out", "lock")))
    require(a.out != a.fixtures and not (a.out.is_relative_to(a.fixtures) or a.fixtures.is_relative_to(a.out)),
            "outputs must be distinct from immutable fixture root")
    with a.lock.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return all_runs(a)


def all_runs(a):
    sig = stock_inputs(a)
    examples = a.core_source / "examples"
    sys.path[:0] = [str(examples / "performance/history-scale"), str(examples / "performance/common")]
    from fixtures import profile as stock_profile
    from proc_sampler import Tree, abort_unobserved_group, read_stat
    seed = anchor_manifest(a, sig, a.workload == "small", a.workload.startswith("two-"))
    profile = synth_profile(stock_profile, a, a.workload)
    proof_sha = find_performance_hint(a, sig, seed, profile)
    out = a.out
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    info = {"capture": a.capture, "workload": a.workload, "inputs_sha256": sig, "spec": seed["spec"],
        "fixture_sha256": sha(a.fixtures / "case.json"), "host_kernel": platform.release(),
        "cpu_affinity": sorted(os.sched_getaffinity(0)), "profile_sha256": hashlib.sha256(profile.encode()).hexdigest(),
        "runner_sha256": sha(Path(__file__)), "late_hook_sha256": sha(HERE / "late_hook.py"),
        "proof_sha256": proof_sha, "finished": False, "scope": "headless, real production paths; no Desktop or external inference"}
    dump(out / "manifest.json", info)
    runs = []
    repeats = 1 if a.capture == "prove" else a.repeats
    for i in range(repeats):
        blocks = ["AB"] if a.capture == "prove" else (["AA", "AB"] if i % 2 == 0 else ["AB", "AA"])
        for block in blocks:
            pair_results = {}
            for slot in ((0, 1) if i % 2 == 0 else (1, 0)):
                name = f"{block}-{i:02}-{slot}"
                variant = "after" if block == "AB" and slot == 1 else "before"
                run = out / name
                run.mkdir()
                active = a.fixtures / "active"
                shutil.copytree(a.fixtures / "frozen", active)
                try:
                    require(tree_hashes(active) == seed["locator_inventory"], "immutable per-run input differs")
                    cfg = active / "configs" / "bench.toml"
                    cfg.parent.mkdir()
                    cfg.write_text(profile)
                    sessions = [entry | {"session_dir": str(active / entry["relative"])}
                                for entry in seed["sessions"]]
                    res = launch(a, getattr(a, variant), run, cfg, sessions, a.fixtures / "workspace", Tree,
                                 abort_unobserved_group, read_stat)
                    res["durable_prefixes"] = [
                        verify_durable(a, session, a.fixtures / "workspace", run / ("verify-" + session["tag"]))
                        for session in sessions
                    ]
                finally:
                    # Keep evidence, but the canonical path must be empty
                    # for the next physical copy. This is only our generated root.
                    active.rename(run / "used-active")
                res.update(run=name, block=block, pair=i, slot=slot, variant=variant, phases=res.get("phases"),
                    whole_workload_memory=res.get("whole_workload_memory"), settled_idle_5_to_10s=res.get("settled_idle_5_to_10s"))
                dump(run / "receipt.json", res)
                pair_results[slot] = res
                runs.append(res)
            require(pair_results[0]["final_text_sha256"] == pair_results[1]["final_text_sha256"], "paired final texts differ")
            if a.workload != "two-prepare-stop":
                def semantics(x):
                    return [[(m["rows"], m["finish"]) for m in s] for s in x["journal_checked"]]
                require(semantics(pair_results[0]) == semantics(pair_results[1]), "paired model row/finish shape differs")
            if a.capture == "prove":
                def roles(x):
                    return [(r["mode"], r["base_hit"], r["fallback"], r["queue"], r["queue_limit_bytes"])
                            for r in x["wire"]]
                if len(seed["sessions"]) == 1:
                    require(roles(pair_results[0]) == roles(pair_results[1]), "model framing/queue shape changed")
    require(stock_inputs(a) == sig, "input binary changed during the benchmark")
    anchor_manifest(a, sig, a.workload == "small", a.workload.startswith("two-"))
    info["finished"] = True
    info["runs_completed"] = len(runs)
    dump(out / "manifest.json", info)
    if a.capture != "prove":
        dump(out / "paired.json", outcome_summary(runs))
    print(json.dumps({"finished": True, "scope": info["scope"], "runs": len(runs),
                      "accepted_RAM500": 0}))


if __name__ == "__main__":
    main()
