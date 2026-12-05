"""Read-only oracle for the instrumented JSONL kill witness (synthetic states only)."""
import hashlib
import json
from uuid import UUID


def _require(condition, msg):
    if not condition:
        raise AssertionError(msg)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_torn_prefix(h1, observed, completion_operation):
    """Supply bytes before H2, while parked/after kill, and actual H2 request key."""
    header, row1, end = h1.split(b"\n")
    _require(end == b"", "baseline H1 must contain exactly two full lines")
    parsed = json.loads(header)
    _require(parsed["format"] == "jsonl-execution-log/v1", "unexpected baseline seal")
    _require(int(parsed["head"], 16) == 1 and int(parsed["end"], 16) == len(h1),
             "unexpected baseline head/extent")
    _require(parsed["prefix"] == _sha(row1+b"\n"), "baseline prefix digest mismatch")
    # Seal/identity and complete admitted row must be byte-identical in the torn image.
    _require(observed.startswith(h1), "previously admitted prefix changed")
    tail = observed[len(h1):]
    prefix = f'{{"id":"{UUID(str(completion_operation))}","seq":2,"record":'.encode("ascii")
    _require(tail.startswith(prefix) and b"\n" not in tail, "missing interrupted bound H2 frame")
    # The temporary hook writes exactly the first half of a real frame, not a
    # logically complete second row that merely lost its trailing newline.
    try:
        json.loads(tail)
    except json.JSONDecodeError:
        pass
    else:
        raise AssertionError("worker left a complete JSON frame")
    return dict(sealed_head=1, sealed_extent=len(h1), physical_extent=len(observed), torn_bytes=len(tail),
                sealed_prefix_preserved=True, before_sha256=_sha(h1), torn_sha256=_sha(observed))
