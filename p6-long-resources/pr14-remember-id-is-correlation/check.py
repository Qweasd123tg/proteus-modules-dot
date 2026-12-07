"""Check that two independent stock remember requests can reuse a correlation ID."""
import argparse, contextlib, hashlib, json, os, pathlib, resource, select
import shutil, signal, sqlite3, subprocess, tempfile, time, uuid

PINS = {
    "cli": "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
    "memory": "f3a16460d2e5441b092285c1b6855ee500243c1bb981388ff0fe022a737daf8a",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
ap = argparse.ArgumentParser(description=__doc__)
for k in (*PINS, "scratch"):
    ap.add_argument("--" + k, required=True, type=pathlib.Path)
a = ap.parse_args()
if not __debug__ or not a.scratch.is_dir() or any(a.scratch.iterdir()):
    ap.error("use nonoptimized Python and an empty --scratch directory")
out = a.scratch.resolve()
bins = {k: getattr(a, k).resolve(strict=True) for k in PINS}
for k, p in bins.items():
    with p.open("rb") as fh:
        assert hashlib.file_digest(fh, "sha256").hexdigest() == PINS[k], k
cli, mem, ref, store = map(str, bins.values())
capacity = {"workspace": 10**20, "tmp": 10**20, "bytes": 0}

def guard():
    for k, folder in (("workspace", out), ("tmp", "/tmp")):
        capacity[k] = min(capacity[k], shutil.disk_usage(folder).free)
        assert capacity[k] >= 2 * 1024**3, (k, capacity[k])
    capacity["bytes"] = max(capacity["bytes"], sum(p.stat().st_size for p in out.rglob("*") if p.is_file()))
    assert capacity["bytes"] < 20 * 1024**2

class Peer:
    def __init__(self, p):
        self.p, self.buffer = p, b""
        self.calls = []
    def next(self, deadline):
        while b"\n" not in self.buffer:
            guard()
            left = deadline - time.monotonic()
            assert left > 0, "stdio timeout"
            if select.select([self.p.stdout], [], [], min(left, 0.25))[0]:
                line = os.read(self.p.stdout.fileno(), 65536)
                assert line, ("stdout EOF", self.p.poll())
                self.buffer += line
                assert len(self.buffer) < 2 * 1024**2
        line, self.buffer = self.buffer.split(b"\n", 1)
        v = json.loads(line)
        assert v["type"] in ("event", "response"), v.get("type")
        if v["type"] == "event":
            assert v.get("event", {}).get("type") != "approval_requested", "unexpected approval"
        return v
    def call(self, request, rid, **kwargs):
        self.p.stdin.write((json.dumps(dict(type=request, id=rid, **kwargs)) + "\n").encode())
        deadline = time.monotonic() + 8
        while True:
            v = self.next(deadline)
            if v["type"] == "response":
                assert v["id"] == rid and v["ok"], v
                self.calls.append((request, rid))
                return v.get("output")

def limit_files():
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024**2, 2 * 1024**2))

@contextlib.contextmanager
def process(root, cfg, name, *selector):
    env = dict(PATH="/usr/bin:/bin", LANG="C", TZ="UTC",
               **{k: str(root) for k in ("HOME", "PROTEUS_HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME")})
    with (root / f"{name}.stderr").open("wb") as err:
        args = [cli, "--config", str(cfg), "--cwd", str(root), *selector, "server", "stdio"]
        with subprocess.Popen(args, env=env, cwd=root, start_new_session=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                              bufsize=0, preexec_fn=limit_files) as p:
            peer = Peer(p)
            try:
                yield peer
                p.stdin.close()
                assert p.wait(timeout=4) == 0, ("nonzero shutdown exit", p.returncode)
                guard()
            except BaseException:
                if p.poll() is None:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait(timeout=4)
                err.flush()
                tail = (root / f"{name}.stderr").read_text(errors="replace")[-2200:]
                if tail:
                    print(tail)
                raise

def assert_db(root, contents):
    db = root / ".proteus/memory.sqlite"
    with contextlib.closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        assert conn.execute("SELECT kind, content FROM memory_items ORDER BY id").fetchall() == [
            ("fact", s) for s in contents
        ], "unexpected synthetic rows"

guard()
with tempfile.TemporaryDirectory(dir=out, prefix="profile-") as td:
    root = pathlib.Path(td)
    cfg = root / "profile.json"
    cfg.write_text(json.dumps({
        "active_provider": "fake", "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "tools": {"enabled": ["remember_fact"]}, "modules": {
            "workflow": "coding.codex_loop", "context": "simple", "policy": "ask_write", "session_storage": "jsonl"},
        "components": {
            "ref": {"command": ref, "exports": {"policy": {"ask_write": {}}, "model": {"fake": {}},
                                                 "context": {"simple": {}}, "workflow": {"coding.codex_loop": {}}}},
            "memory": {"command": mem, "cwd": td, "exports": {"tool": {"sqlite_memory": {}}}},
            "storage": {"command": store, "exports": {"session_storage": {"jsonl": {}}}}},
        "module_config": {"policy": {"ask_write": {"allow": ["remember_fact"], "ask_before": []}},
                          "model": {"fake": {"implementation": "fake"}}},
    }), encoding="utf-8")
    rid = "remember-fixture-correlation"
    nonce = uuid.uuid4().hex[:12]
    facts = [f"synthetic preference {nonce} A", f"synthetic preference {nonce} B"]
    with process(root, cfg, "writer-A", "--new-session") as live:
        session = pathlib.Path(live.call("config_summary", "info-A")["session_dir"])
        assert session.is_relative_to(root)
        first = live.call("remember", rid, kind="fact", content=facts[0])
        assert first == {"kind": "fact", "content": facts[0]}, first
        live.call("shutdown", "stop-A")
    assert_db(root, facts[:1])
    with process(root, cfg, "writer-B", "--new-session") as live:
        other = pathlib.Path(live.call("config_summary", "info-B")["session_dir"])
        assert other.is_relative_to(root) and other != session
        second = live.call("remember", rid, kind="fact", content=facts[1])
        assert second == {"kind": "fact", "content": facts[1]}, second
        live.call("shutdown", "stop-B")
    assert_db(root, facts)
    guard()
out.joinpath("result.json").write_text(json.dumps({
    "result": "pass", "core_tree": "b657aa95ab8ef9e92f8a7f65aa19925a17960733",
    "sha256": PINS, "same_stdio_request_id_in_separate_connections": rid,
    "different_stock_sessions": True, "ordered_ack_contents": [first, second],
    "rows_after_first_shutdown": 1, "rows_after_second_shutdown": 2,
    "both_cli_exits": [0, 0], "setup_or_result_read_api_tested": False,
    "capacity": capacity,
}, indent=2) + "\n")
