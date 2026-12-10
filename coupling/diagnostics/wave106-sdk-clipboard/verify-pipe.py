import json
import os
from pathlib import Path
import subprocess

# All writes are stdout-only. Closing the read side must not panic the SDK.
for variant in ("before", "after"):
    frames = Path(variant, "wire.ndjson").read_bytes().split(b"\n")
    assert frames.pop() == b""
    assert len(frames) == 10
    values = [json.loads(line) for line in frames]
    assert all(list(x) == ["type", "text"] and x["type"] == "clipboard" for x in values)
    assert [len(v["text"]) for v in values[5:8]] == [8191, 8192, 8193]
    assert values[8]["text"] == "src/file.rs"
    assert len(values[-1]["text"].encode()) == 80000
    for _ in range(3):
        read_side, write_side = os.pipe()
        os.close(read_side)
        with subprocess.Popen([f"{variant}/fixture", variant], stdout=write_side, stderr=subprocess.PIPE) as proc:
            os.close(write_side)
            stderr = proc.communicate(timeout=5)[1]
            assert proc.returncode == 0, stderr
    print(variant, "10 frames; 3 closed-pipe exits")
