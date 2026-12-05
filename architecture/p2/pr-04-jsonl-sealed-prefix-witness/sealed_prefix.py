"""Disposable storage-state witness, never a released RecordStore implementation."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, replace
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
from typing import Any

FORMAT = "jsonl-sealed-prefix-proof/1"
MAX_BYTES = 2 * 1024 * 1024


def encode(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def identity(scope: str, name: str, incarnation: str) -> str:
    return digest(encode([FORMAT, scope, name, incarnation]))


def encode_head(binding: str, count: int, end: int, prefix: str) -> bytes:
    body = {"format": FORMAT, "id": binding, "count": f"{count:016x}",
            "end": f"{end:016x}", "prefix": prefix}
    return encode({**body, "checksum": digest(encode(body))})


HEAD_BYTES = len(encode_head("0" * 64, 0, 0, digest(b"")))
BINDING = identity("test-scope", "test-log", "first-incarnation")


class Invalid(Exception):
    pass


class Held(Exception):
    pass


@dataclass(frozen=True)
class Observation:
    state: str
    reason: str = ""
    count: int = 0
    last: Any = None


def parse_header(raw: bytes, binding: str) -> tuple[int, int, str]:
    if len(raw) != HEAD_BYTES or not raw.endswith(b"\n"):
        raise Invalid("short or incomplete seal")
    try:
        row = json.loads(raw)
        count = int(row["count"], 16)
        end = int(row["end"], 16)
        prefix = row["prefix"]
        if len(bytes.fromhex(prefix)) != 32:
            raise Invalid("invalid prefix digest")
        if (count < 0 or end < HEAD_BYTES or end > MAX_BYTES
                or raw != encode_head(binding, count, end, prefix)):
            raise Invalid("wrong identity, torn, or invalid seal")
    except (KeyError, ValueError, TypeError, UnicodeError, RecursionError) as error:
        raise Invalid("invalid seal fields") from error
    return count, end, prefix


def observe(fd: int, binding: str) -> Observation:
    size = os.fstat(fd).st_size
    if size < HEAD_BYTES or size > MAX_BYTES:
        raise Invalid("file size outside proof bounds")
    count, end, prefix = parse_header(os.pread(fd, HEAD_BYTES, 0), binding)
    if end > size:
        raise Invalid("committed row missing")
    data = os.pread(fd, end - HEAD_BYTES, HEAD_BYTES)
    if len(data) != end - HEAD_BYTES or digest(data) != prefix:
        raise Invalid("committed prefix disagrees with seal")
    lines = data.split(b"\n")
    if lines.pop() != b"" or len(lines) != count:
        raise Invalid("committed row count or boundary disagrees with seal")
    last = None
    for seq, raw in enumerate(lines, 1):
        try:
            row = json.loads(raw)
            last = row["value"]
            if raw + b"\n" != encode({"seq": seq, "value": last}):
                raise Invalid("invalid committed row or sequence")
        except (KeyError, ValueError, TypeError, UnicodeError, RecursionError) as error:
            raise Invalid("invalid committed row") from error
    if size != end:
        return Observation("UNCONFIRMED", "bytes beyond committed head")
    return Observation("CANDIDATE_PRESENT" if count else "CANDIDATE_EMPTY",
                       count=count, last=last)


@contextmanager
def open_existing(path: Path, exclusive: bool):
    flags = (os.O_RDWR if exclusive else os.O_RDONLY) | os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EAGAIN, errno.EACCES):
                raise Held from error
            raise
        yield fd
    finally:
        os.close(fd)


def inspect(path: Path, binding: str = BINDING) -> Observation:
    return classify(path, binding, verify=False, sync=os.fsync)


def recover_existing(path: Path, binding: str = BINDING, sync=os.fsync) -> Observation:
    """Explicit durability adoption. Open-existing, never changes logical bytes."""
    return classify(path, binding, verify=True, sync=sync)


def classify(path: Path, binding: str, *, verify: bool, sync) -> Observation:
    try:
        with open_existing(path, exclusive=verify) as fd:
            observed = observe(fd, binding)
            if not verify or observed.state == "UNCONFIRMED":
                return observed
            try:
                sync(fd)
            except OSError:
                return Observation("UNCONFIRMED", "recovery sync failed")
            return replace(observed, state="VERIFIED_PRESENT" if observed.count else "VERIFIED_ABSENT")
    except Invalid as error:
        return Observation("CORRUPT", str(error))
    except Held:
        return Observation("HELD", "exclusive writer or recovery owns the log")
    except OSError as error:
        return Observation("UNAVAILABLE", str(error))


def put(fd: int, data: bytes, offset: int) -> None:
    while data:
        n = os.pwrite(fd, data, offset)
        if n <= 0:
            raise OSError(errno.EIO, "short write")
        data = data[n:]
        offset += n


def create_initial(path: Path, binding: str = BINDING) -> None:
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        put(fd, encode_head(binding, 0, HEAD_BYTES, digest(b"")), 0)
        os.fsync(fd)
    finally:
        os.close(fd)
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


CRASH_PHASES = (
    "before-append", "partial-row", "row-before-sync", "row-after-sync",
    "torn-seal", "seal-before-sync", "seal-after-sync",
)


def append(path: Path, value: Any, *, binding: str = BINDING, park_at=None, open_sync=os.fsync) -> int:
    def park(phase: str) -> None:
        if phase == park_at:
            print(phase, flush=True)
            while True:
                signal.pause()

    with open_existing(path, exclusive=True) as fd:
        observed = observe(fd, binding)
        if not observed.state.startswith("CANDIDATE_"):
            raise Invalid("writer cannot implicitly resolve unconfirmed state")
        # A newly opened writer must not build on bytes whose commitment is only
        # structural. Same-owner subsequent appends need not reopen/revalidate.
        open_sync(fd)
        count, end, _ = parse_header(os.pread(fd, HEAD_BYTES, 0), binding)
        old = os.pread(fd, end - HEAD_BYTES, HEAD_BYTES)
        row = encode({"seq": count + 1, "value": value})
        if end + len(row) > MAX_BYTES:
            raise Invalid("log exceeds proof bounds")
        seal = encode_head(binding, count + 1, end + len(row), digest(old + row))
        assert len(seal) == HEAD_BYTES
        park("before-append")
        if park_at == "partial-row":
            put(fd, row[:len(row) // 2], end)
            park("partial-row")
        put(fd, row, end)
        park("row-before-sync")
        os.fdatasync(fd)
        park("row-after-sync")
        if park_at == "torn-seal":
            put(fd, seal[:len(seal) // 2], 0)
            park("torn-seal")
        put(fd, seal, 0)
        park("seal-before-sync")
        os.fsync(fd)
        park("seal-after-sync")
        return count + 1  # No durability ACK before head sync.


if __name__ == "__main__":
    # A worker's stdout rendezvous marks the exact point where the controller kills it.
    assert len(sys.argv) == 4 and sys.argv[1] == "worker" and sys.argv[3] in CRASH_PHASES
    append(Path(sys.argv[2]), {"test-value": 42}, park_at=sys.argv[3])
