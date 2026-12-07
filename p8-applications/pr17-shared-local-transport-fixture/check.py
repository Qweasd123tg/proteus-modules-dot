"""Run isolated transport cases twice; emit only sanitized, deterministic receipts."""
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
from select import select
import socket
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


class LocalHTTP(http.client.HTTPConnection):
    def __init__(self, fd):
        super().__init__("test-fixture.invalid", timeout=4)
        self.sock = fd
        self.sock.settimeout(self.timeout)

    def connect(self):
        raise AssertionError("fixture must never connect or listen on a network address")

    def post(self, body, path="/fixture", headers=None):
        self.request("POST", path, body, headers or {})
        res = self.getresponse()
        return res.status, json.loads(res.read())


def encoded(obj):
    return json.dumps(obj, separators=(",", ":")).encode()


def line_from(pipe):
    assert select([pipe], [], [], 5)[0], "fixture timed out"
    return pipe.readline()


@contextmanager
def started(pipe_role):
    pairs = [socket.socketpair() for _ in range(4)]
    child_fds = tuple(entry[1].fileno() for entry in pairs)
    with tempfile.TemporaryDirectory(prefix="p8-fixture-") as d:
        root = Path(d)
        proc = subprocess.Popen([sys.executable, "-IB", str(HERE / "fixture.py"),
            "--fixture-child", pipe_role, *map(str, child_fds)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=child_fds,
            env={"LC_ALL": "C", "PATH": "/usr/bin:/bin", "HOME": d, "XDG_STATE_HOME": d,
                 "XDG_CONFIG_HOME": d, "XDG_CACHE_HOME": d, "TMPDIR": d},
            cwd=d, bufsize=0)
        for _, end in pairs:
            end.close()
        clients = {r: LocalHTTP(e[0]) for r, e in zip(
            ("owner", "reader", "other", "denied"), pairs, strict=True)}
        try:
            assert line_from(proc.stderr) == b"ready\n"
            assert not select([proc.stdout], [], [], 0)[0], "unsolicited stdio chat/bootstrap event"
            yield proc, clients, root
        finally:
            for client in clients.values():
                client.close()
            if not proc.stdin.closed:
                proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
                raise
            finally:
                proc.stdout.close()
                proc.stderr.close()


def stdio(proc, raw):
    proc.stdin.write(raw + b"\n")
    proc.stdin.flush()
    return json.loads(line_from(proc.stdout))


def close(proc):
    if not proc.stdin.closed:
        proc.stdin.close()
    assert proc.wait(timeout=5) == 0
    assert proc.stdout.read() == b"", "unexpected extra stdout event"
    lines = proc.stderr.read().splitlines()
    assert len(lines) == 1, lines
    return json.loads(lines[0])


def start(key, *values):
    return {"op": "start", "delivery_key": key, "input": {"values": list(values)}}


def lookup(ident):
    return {"op": "result", "id": ident}


def bad(code):
    return {"ok": False, "error": code}


def run():
    with started("owner") as (proc, client, root):
        http = client["owner"].post
        req = start("accepted", -12, 7, 7)
        result = stdio(proc, encoded(req))
        assert set(result) == {"ok", "id", "aggregate"} and result["ok"]
        assert result["aggregate"] == {"count": 3, "sum": 2, "min": -12, "max": 7}
        ident = result["id"]
        query = encoded(lookup(ident))
        assert (200, result) == http(encoded(req)) == http(query) == client["reader"].post(query)
        assert stdio(proc, query) == result
        assert client["reader"].post(encoded(req)) == (403, bad("denied"))
        assert client["denied"].post(query) == (403, bad("denied"))
        assert client["denied"].post(encoded(req)) == (403, bad("denied"))
        conflict = encoded(start("accepted", -13, 7, 7))
        assert http(conflict) == (409, bad("conflict"))
        assert stdio(proc, conflict) == bad("conflict")
        other = client["other"].post(query)
        missing = client["other"].post(encoded(lookup("00000000-0000-0000-0000-000000000000")))
        assert other == missing == (404, bad("not_found"))

        second = http(encoded(start("from-http", 40, 2)))
        assert second[0] == 200 and second[1]["aggregate"]["sum"] == 42
        assert stdio(proc, encoded(lookup(second[1]["id"]))) == second[1]

        invalid = [
            encoded({**req, "owner": "other"}),
            encoded({**req, "method": "arbitrary"}),
            encoded({**req, "worker": "client-field", "path": "client-field", "grants": []}),
            encoded({"op": "invoke"}),
            encoded({**lookup(ident), "installation": "other"}),
            encoded(start("x")),
            encoded(start("x", *([1] * 65))),
            encoded(start("x", True)),
            encoded(start("x", 1_000_001)),
            encoded(start("not a key", 1)),
            encoded({"op": "result", "id": "missing"}),
            b'{"op":"start","delivery_key":"x","input":{"values":[1],"values":[9]}}',
            b'{"op":"result","op":"start","id":"00000000-0000-0000-0000-000000000000"}',
            b"\xff",
        ]
        expected = (400, bad("invalid"))
        for body in invalid:
            assert http(body) == expected
            assert stdio(proc, body) == expected[1]
        # Bound is enforced before decoding. The request remains invalid even with a well-formed object at its tail.
        over = (b" " * 2100) + encoded(req)
        assert http(over) == expected
        assert stdio(proc, over) == expected[1]
        stats = close(proc)
        assert stats == {"starts": 5, "reads": 6, "computes": 2, "entries": 2}, stats
        assert list(root.iterdir()) == []

    with started("denied") as (proc, client, root):
        assert stdio(proc, encoded(req)) == client["denied"].post(encoded(req))[1] == bad("denied")
        assert stdio(proc, query) == client["denied"].post(query)[1] == bad("denied")
        # An unknown transport address must not rebind authority.
        assert client["owner"].post(query, "/fixture?installation=other") == (404, bad("not_found"))
        assert close(proc) == {"starts": 0, "reads": 0, "computes": 0, "entries": 0}
        assert list(root.iterdir()) == []

    with started("reader") as (proc, client, root):
        assert stdio(proc, encoded(start("a", 5))) == bad("denied")
        assert stdio(proc, query) == client["reader"].post(query)[1] == bad("not_found")
        assert close(proc) == {"starts": 0, "reads": 2, "computes": 0, "entries": 0}
        assert list(root.iterdir()) == []

    return {
        "transport": ["HTTP/1.1 over inherited AF_UNIX socketpair", "JSONL via child stdio"],
        "shared_typed_dispatch": True, "admitted_operations": ["start", "result"],
        "compute_on_duplicate": False, "changed_duplicate_conflict": True,
        "unknown_and_other_installation_identical": True, "backend_calls_without_grant": 0,
        "invalid_pairs": len(invalid) + 1, "read_only_denies_start": True,
        "successful_computations": stats["computes"], "synthetic_root_created_files": 0,
        "cold_read_test": "no_result_after_child_exit_RAM_mock_is_not_durable",
        "product_changes": False, "core_or_worker_used": False,
    }


if __name__ == "__main__":
    rounds = [run(), run()]
    assert rounds[0] == rounds[1]
    print(json.dumps({"identical_rounds": len(rounds), **rounds[0]}, indent=2))
