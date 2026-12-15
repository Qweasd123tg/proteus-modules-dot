"""Compare an offline, deterministic SDK/worker stdio trace across two builds."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path


def trace(package):
    yield {"type": "hello", "protocol": 1, "workspace": "/fixture"}
    for index in range(4):
        a, b, c = (f"{letter}{index}" for letter in "abc")
        first = f"/session-{index}"
        second = f"/session-extra-{index}"
        uid = "view/тест🙂" * 33 + str(index)

        for context, session in [(a, first), (b, first), (c, second)]:
            address = {"context": context, "session_dir": session}
            yield {"type": "context", **address}
            yield {
                "type": "session_snapshot",
                "state": {
                    "context": {"used": 1234, "max": 8000},
                    "config": {"model": {"provider": "sample", "name": "model"}},
                    "activity": {"running_runs": 0},
                },
                "entries": [],
                **address,
            }

        for suffix, context, surface in [
            ("a", a, "badge"),
            ("b", b, "popup"),
            ("c", b, "page"),
            ("a", a, "popup"),
            ("a", a, "page"),
            ("b", b, "badge"),
            ("c", b, "preview"),
        ]:
            if package == "git" and surface not in ("badge", "preview"):
                surface = "document"
            frame = {
                "type": "render",
                "context": context,
                "session_dir": first,
                "view": uid + suffix,
                "surface": surface,
            }
            if package == "git" and surface == "document":
                frame["argument"] = "changes"
            # Repeated renders must not count as additional readers.
            yield frame
            yield frame

        yield {"type": "rehost", "view": uid + "a", "context": b}
        yield {"type": "rehost", "view": uid + "b", "context": c}
        yield {"type": "event", "context": c, "session_dir": second, "event": "run_settled"}
        for suffix in "cab":
            yield {"type": "close", "view": uid + suffix}
        for context in (a, b, c):
            yield {"type": "close_context", "context": context}


def capture(executable, data):
    result = subprocess.run(
        [executable], input=data, capture_output=True, timeout=10, check=True
    )
    if result.stderr:
        raise RuntimeError(result.stderr.decode(errors="replace"))
    lines = result.stdout.splitlines()
    if len(lines) <= 8:
        raise RuntimeError(f"unexpectedly short trace ({len(lines)} frames)")
    return {
        "inputs": len(data.splitlines()),
        "frames": len(lines),
        "types": sorted({json.loads(line)["type"] for line in lines}),
        "bytes": len(result.stdout),
        "sha256": hashlib.sha256(result.stdout).hexdigest(),
    }


def main(executable, output, package):
    data = b"".join(json.dumps(frame).encode() + b"\n" for frame in trace(package))
    receipt = capture(executable, data)
    for _ in range(2):
        if capture(executable, data) != receipt:
            raise RuntimeError("worker output changed across repeated runs")
    Path(output).write_text(json.dumps(receipt, sort_keys=True) + "\n")
    print(package, receipt)


if __name__ == "__main__":
    main(*sys.argv[1:])
