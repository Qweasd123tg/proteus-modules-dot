"""Compare UsageSummary over stdio and HTTP for one disposable test session."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import tomllib
import urllib.parse

source, cli, reference, storage = (Path(p).resolve(strict=True) for p in sys.argv[1:])
with tempfile.TemporaryDirectory(prefix="proteus-usage-parity-") as tmp:
    places = Path(tmp)
    config = tomllib.loads((source / "examples/configs/proteus.one-component.example.toml").read_text())
    config.pop("instructions", None)
    config["components"]["reference-agent"]["command"] = str(reference)
    config["components"]["session-storage"]["command"] = str(storage)
    conf = places / "config.json"
    conf.write_text(json.dumps(config))
    env = {k: str(places) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR")}
    env.update(PATH=os.defpath, LANG="C")
    base = [str(cli), "--config", str(conf), "--cwd", str(places)]
    seed = subprocess.run(base + ["--new-session", "ordinary synthetic greeting"], env=env, cwd=places, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=45, check=True)
    assert "Fake final answer." in seed.stdout
    journals = list(places.rglob("journal.jsonl"))
    assert len(journals) == 1, "expected a single disposable journal"
    journal, = journals
    original_digest = hashlib.sha256(journal.read_bytes()).hexdigest()
    base += ["--resume-session", str(journal.parent)]

    request = {"type": "usage_summary", "id": "synthetic-usage-parity"}
    stdio = subprocess.run(
        base + ["server", "stdio"], env=env, cwd=places, text=True, timeout=30, check=True, capture_output=True,
        input=json.dumps(request) + "\n" + json.dumps({"type": "shutdown", "id": "quit"}) + "\n")
    replies = [json.loads(line) for line in stdio.stdout.splitlines() if line.startswith("{")]
    indexed = [r for r in replies if r.get("id") == request["id"]]
    assert len(indexed) == 1
    stdio_reply, = indexed
    assert stdio_reply.get("ok") and stdio_reply.get("output", {}).get("requests"), stdio_reply
    assert hashlib.sha256(journal.read_bytes()).hexdigest() == original_digest

    with subprocess.Popen(base + ["server", "http", "--host", "127.0.0.1", "--port", "0", "--ready-stdout"],
                          env=env, cwd=places, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as server:
        try:
            assert select.select([server.stdout], [], [], 12)[0], "HTTP server did not become ready"
            ready = json.loads(server.stdout.readline())
            origin = urllib.parse.urlsplit(ready["origin"])
            assert ready["type"] == "http_ready" and origin.hostname == "127.0.0.1"
            http = http.client.HTTPConnection(origin.hostname, origin.port, timeout=12)
            http.request("POST", "/request?" + urllib.parse.urlencode({"session_dir": str(journal.parent)}),
                         body=json.dumps(request), headers={"Content-Type": "application/json"})
            response = http.getresponse()
            assert response.status == 200, response.status
            reply = json.load(response)
            assert reply == stdio_reply, (stdio_reply, reply)
            http.request("POST", "/request", body='{"type":"shutdown","id":"quit"}',
                         headers={"Content-Type": "application/json"})
            assert http.getresponse().status == 200
            http.close()
            assert server.wait(timeout=10) == 0
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
    assert hashlib.sha256(journal.read_bytes()).hexdigest() == original_digest
    print(f"PASS: equal HTTP and stdio UsageSummary, {len(reply['output']['requests'])} stored request(s), journal unchanged")
