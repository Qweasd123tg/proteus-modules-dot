"""Compare terminal addressed frames and the ordered document-open stream."""
import hashlib
import json
from pathlib import Path
import sys


def summary(path):
    last = {}
    opened = []
    for raw in Path(path).read_bytes().splitlines():
        frame = json.loads(raw)
        if frame["type"] == "open_document":
            opened.append(raw)
        else:
            assert frame["type"] in ("view", "badge"), frame["type"]
            last[(frame["type"], frame.get("session_dir", ""), frame.get("view", ""))] = raw
    assert len(last) == 11 and len(opened) == 6
    result = b"\n".join([last[k] for k in sorted(last, key=repr)] + opened)
    print(Path(path).name, len(result), hashlib.sha256(result).hexdigest())
    return result


first = summary(sys.argv[1])
for path in sys.argv[2:]:
    assert first == summary(path), path
