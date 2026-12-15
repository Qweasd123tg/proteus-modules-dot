"""Exercise the real TPS executable against a synthetic, local-only API."""
import json
import queue
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


def sample(start, end, output, model="m", origin="direct"):
    return dict(origin=origin, status="completed", model=dict(provider="p", model=model),
                started_at_ms=start, finished_at_ms=end,
                usage=dict(output_tokens=output, reasoning_output_tokens=437))


s = sample(0, 1000, 17)
cases = {
    # latest rows, badge, reason (if unmeasured)
    "/valid": ([s], "17 TPS", None),
    "/zero": ([sample(0, 1000, 0)], "0 TPS", None),
    "/tie": ([s, sample(0, 1000, 93)], "93 TPS", None),
    "/fractional": ([s, sample(0, 2000.5, 41)], "17 TPS", None),
    "/other": ([s, sample(0, 2000, 400, "n")], "17 TPS", None),
    "/none": ([], "— TPS", None),
    "/start": ([s, sample(0.25, 3000, None)], "— TPS", "Провайдер не сообщил время начала запроса."),
    "/duration": ([s, sample(-(2**63), 3000, None)], "— TPS",
                  "Длительность запроса неизвестна или некорректна."),
    "/output": ([s, sample(0, 3000, -1)], "— TPS", "Провайдер не сообщил число выходных токенов."),
}
ledger = [
    sample(1000.5, 2000.75, 50), sample(0, 3000, 30),
    sample(100, 100, 33), sample(0, 3000, None),
    sample(0, 1000, 203, "n"), sample(0, 1000, 301, origin="helper"),
]
# (50 + 30) / (1 + 3) = 20, not the mean of the per-row rates.
queries = []


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        args = parse_qs(url.query)
        session, = args.pop("session_dir")
        assert session in cases
        assert url.path in ("/usage", "/usage/latest")
        latest = url.path.endswith("/latest")
        assert args == (dict(source=["cache"], provider=["p"], model=["m"]) if latest
                        else dict(source=["cache"])), args
        queries.append((session, url.path))
        rows = cases[session][0] if latest else ledger
        body = json.dumps(dict(requests=rows)).encode()
        self.send_response(200)
        self.send_header("Connection", "close")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main(binary, mounted):
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.025,), daemon=True).start()
    child = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             encoding="utf-8", bufsize=1)
    frames = queue.Queue()

    def receive():
        for line in child.stdout:
            frames.put(json.loads(line))

    threading.Thread(target=receive, daemon=True).start()

    def send(**body):
        print(json.dumps(body), file=child.stdin, flush=True)

    def read(session, view, wanted):
        until = time.monotonic() + 4.0
        seen = []
        while True:
            try:
                msg = frames.get(timeout=max(until - time.monotonic(), 0))
            except queue.Empty:
                raise AssertionError((session, view, wanted, queries, seen, child.poll()))
            seen.append(msg)
            if msg.get("session_dir") == session and msg.get("view") == view:
                if wanted in json.dumps(msg, ensure_ascii=False):
                    return msg

    try:
        send(type="hello", protocol=1, features=["session.state_only.v1"], workspace="/fixture",
             server=dict(origin=f"http://127.0.0.1:{server.server_port}", token="fixture"))
        expected = []
        for session, (_, text, reason) in cases.items():
            address = dict(context="fixture", session_dir=session)
            send(type="session_snapshot", **address, entries=[],
                 state=dict(config=dict(model=dict(provider="p", name="m"))))
            send(type="render", **address, view="a", surface="badge")
            badge = read(session, "a", text)
            assert badge["face"]["text"] == text
            assert badge["hidden"] == (text == "— TPS")
            expected.append((session, "/usage/latest"))
            print(json.dumps(badge, ensure_ascii=False))
            for view in ["b", "c"]:
                send(type="render", **address, view=view, surface="popup")
                popup = read(session, view, reason or "В среднем · 20 TPS")
                root = popup["root"]
                assert root["children"][0]["text"] == f"Последний · {text}"
                print(json.dumps([session, view, root], ensure_ascii=False))
            if reason is None:
                expected.append((session, "/usage"))
            # Isolate each input. A new session_snapshot redraws all mounted
            # views, even without an explicit render of the next popup.
            if not mounted:
                for view in ("c", "b", "a"):
                    send(type="close", **address, view=view)
        child.stdin.close()
        assert child.wait(timeout=3) == 0
        assert queries == expected, queries
        print(json.dumps(queries))
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main(sys.argv[1], '--mounted' in sys.argv[2:])
