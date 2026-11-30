"""Compare two extracted selected Mermaid ZIPs on Linux, using inert diagrams."""
import argparse
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import tempfile
import threading
import time


THEME = {"foreground": "#eeeeee", "background": "#111111", "muted": "#999999",
         "border": "#555555", "accent": "#99aaff", "danger": "#ff9999",
         "surface": "#222222", "surface_alt": "#333333",
         "font_family": "sans-serif", "font_family_mono": "monospace"}


def until(condition, timeout=5):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "mermaid lifecycle condition timed out"
        time.sleep(0.01)


def exists(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def check(package):
    frames = []
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        trace = scratch / "started"
        node = scratch / "node"
        node.write_text('#!/bin/sh\nprintf "%s\\n" "$$" >> "$MERMAID_TRACE"\nexec "$MERMAID_NODE" "$@"\n')
        node.chmod(0o755)
        env = {**os.environ, "PATH": f"{scratch}:{os.environ['PATH']}",
               "MERMAID_TRACE": str(trace), "MERMAID_NODE": shutil.which("node")}
        with subprocess.Popen([package / "bin/mermaid-render"], cwd=package, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
            messages = queue.Queue()

            def read():
                for line in p.stdout:
                    messages.put(line)

            threading.Thread(target=read, daemon=True).start()

            def send(message):
                p.stdin.write(json.dumps(message, ensure_ascii=False).encode() + b"\n")
                p.stdin.flush()

            def view(name):
                line = messages.get(timeout=10)
                message = json.loads(line)
                assert message["view"] == name, message
                frames.append(line)
                return message

            def pids():
                return [int(n) for n in trace.read_text().splitlines()] if trace.exists() else []

            def render(view_name, source, session="/synthetic/one", context="left", surface="content"):
                send({"type": "render", "context": context, "session_dir": session,
                      "view": view_name, "surface": surface, "content": {
                          "language": "mermaid", "source": source, "source_revision": 1,
                          "context": {"theme": THEME}}})
                return view(view_name)

            try:
                send({"type": "hello", "protocol": 4, "features": ["surfaces.content.v1",
                      "widgets.svg.v1", "surfaces.preview.v1"]})
                send({"type": "context", "context": "left", "session_dir": "/synthetic/one"})
                assert pids() == [], "worker should be lazy"
                first = render("first", "flowchart LR\n A[Привет]-->B[Мир]")
                assert first["root"]["type"] == "svg" and "Привет" in first["root"]["source"]
                worker, = pids()
                assert exists(worker)
                second = render("first", "flowchart LR\n A[Привет]-->B[Мир]")
                assert first["root"] == second["root"] and pids() == [worker]
                preview = render("preview", "", surface="preview")
                assert preview["root"]["type"] == "svg" and "Проверка" in preview["root"]["source"]
                assert pids() == [worker]
                send({"type": "context", "context": "right", "session_dir": "/synthetic/two"})
                shared = render("shared", "sequenceDiagram\n A->>B: Готово",
                                session="/synthetic/two", context="right")
                assert shared["root"]["type"] == "svg" and pids() == [worker]
                send({"type": "close", "view": "shared"})
                send({"type": "close", "view": "first"})
                assert exists(worker)
                send({"type": "close", "view": "preview"})
                until(lambda: not exists(worker))
                error = render("invalid", "unsupported Привет")
                assert error["type"] == "content_error" and error["error"], error
                assert len(pids()) == 2
                until(lambda: not exists(pids()[-1]))
                send({"type": "close", "view": "invalid"})
                next_view = render("reopen", "sequenceDiagram\n A->>B: Готово")
                assert next_view["root"]["type"] == "svg"
                assert len(pids()) == 3 and exists(pids()[-1])
                p.stdin.close()
                assert p.wait(timeout=5) == 0
                until(lambda: not exists(pids()[-1]))
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait(timeout=5)
    return frames


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("changed", type=Path)
    args = parser.parse_args()
    before = check(args.stock.resolve())
    after = check(args.changed.resolve())
    assert before == after, "native wire bytes differ"
    print(f"{len(before)} exact frames, {sum(map(len, before))} bytes; worker reaped on last close and EOF")
