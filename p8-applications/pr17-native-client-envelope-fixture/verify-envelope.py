"""Black-box fixture using the existing socketpair and child-stdio harness."""
import check
from check import close, encoded, started, stdio
import json
from pathlib import Path
import subprocess
import sys

BINARY = Path(sys.argv[1]).resolve()
def exercise():
    with started("owner") as (proc, peers, root):
        def check(route, request, status=200):
            payload = encoded(request)
            if route == "stdio":
                reply = stdio(proc, payload)
            else:
                actual, reply = peers[route].post(payload)
                assert actual == status, (actual, reply)
            frames.append(reply)
            return reply

        launch = {"type": "start_v1", "delivery_key": "sample", "input": {"values": [3, 5]}}
        frames = []
        first = check("stdio", dict(launch, id="stdio-first"))
        pending = check("owner", dict(launch, id="http-repeat"))
        assert first["output"] == pending["output"]
        lookup = {"type": "result_v1", "execution_id": first["output"]["execution_id"]}
        check("owner", dict(lookup, id="http-read"))
        check("stdio", dict(lookup, id="stdio-read"))
        check("reader", dict(launch, id="http-declined"))
        check("owner", dict(launch, type="start_v2", id="http-v2"), 400)
        check("stdio", dict(launch, type="start_v2", id="stdio-v2"))
        verified = subprocess.run([str(BINARY)], input=encoded(frames),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=5)
        assert verified.stdout == b"7 actual Rust DTO decodes\n"
        assert close(proc) == {"starts": 2, "reads": 2, "computes": 1, "entries": 1}
        assert not list(root.iterdir())
        return {"rust_dto_frames": len(frames), "arithmetic_evaluations": 1,
                "app_files_created": 0, "cold_recovery_tested": False,
                "ordinary_core_or_cli_launched": False}

base = check.HERE
try:
    check.HERE = base / "legacy"
    with started("owner") as (proc, peers, root):
        raw = encoded({"op": "start", "delivery_key": "legacy", "input": {"values": [3, 5]}})
        old = stdio(proc, raw)
        assert old["ok"] and old["aggregate"]["sum"] == 8
        assert peers["owner"].post(raw) == (200, old)
        verified = subprocess.run([str(BINARY), "--legacy"], input=encoded(old),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=5)
        assert verified.stdout == b"legacy fixture reply is not a Rust response\n"
        assert close(proc)["computes"] == 1
        assert not list(root.iterdir())
finally:
    check.HERE = base

reports = [exercise(), exercise(), exercise()]
assert reports[0] == reports[1] == reports[2]
print(json.dumps({"identical_process_rounds": len(reports), "legacy_arithmetic_passes_but_rust_rejects_old_envelope": True, **reports[0]}, indent=2))
