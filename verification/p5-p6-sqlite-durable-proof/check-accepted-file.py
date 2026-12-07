#!/usr/bin/env python3
"""Standalone real process/SQLite witness. All input and authority are synthetic."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import struct
import subprocess
import sys
import tempfile

MAX = 64 * 1024
SEQ = 2
MAGIC = b"P6OPQ1\0\0"
ROW = struct.Struct("<8s128sQI32s")
BINDING = b"".join(n.to_bytes(16, "big") for n in range(1, 9))
OPERATION = BINDING[-16:]
DB = "private-authority.sqlite3"
OBJECT = "opaque-result-lab-v1.bin"
BODY = b"\x00opaque\xff synthesized\r\n"
EXIT_LOST_ACK = 74


class Rejected(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Rejected(message)


def encode(binding, body):
    require(1 <= len(body) <= MAX, "artifact outside accepted size range")
    return ROW.pack(MAGIC, binding, SEQ, len(body), hashlib.sha256(body).digest())


def decode(frame, binding, sequence, operation):
    require(sequence == SEQ and operation == binding[-16:], "wrong physical terminal row")
    require(isinstance(frame, bytes) and len(frame) == ROW.size, "malformed result reference")
    magic, owner, seq, size, sha = ROW.unpack(frame)
    require(magic == MAGIC and owner == binding and seq == SEQ, "wrong reference version or binding")
    require(1 <= size <= MAX, "malformed result length")
    return size, sha


@contextlib.contextmanager
def private_root(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
                "not an installed private owner root")
        yield fd
    finally:
        os.close(fd)


@contextlib.contextmanager
def database(root, *, write):
    path = root / DB
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1,
            "not the private authoritative database")
    mode = "rw" if write else "ro"
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True,
                                           isolation_level=None)) as conn:
        if write:
            conn.execute("PRAGMA synchronous=FULL")
            require(conn.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                    "unexpected journal mode")
        else:
            conn.execute("PRAGMA query_only=ON")
        yield conn


def install(root):
    """Fixture supervisor owns admission; no handle accepted from body or provider."""
    with private_root(root) as directory:
        os.close(os.open(DB, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory))
        with database(root, write=True) as conn:
            conn.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE installed (
                    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
                    binding BLOB NOT NULL CHECK(typeof(binding) = 'blob' AND length(binding) = 128)
                );
                CREATE TABLE terminal (
                    seq INTEGER PRIMARY KEY CHECK(seq = 2),
                    op BLOB NOT NULL UNIQUE CHECK(typeof(op) = 'blob' AND length(op) = 16),
                    reference BLOB NOT NULL
                        CHECK(typeof(reference) = 'blob' AND length(reference) = 180)
                );
            """)
            conn.execute("INSERT INTO installed VALUES(1, ?)", (BINDING,))
            conn.execute("COMMIT")
        os.fsync(directory)


def selected_terminal(conn, binding):
    # The containing transaction pins both observations to the same snapshot.
    require(conn.execute("SELECT binding FROM installed").fetchall() == [(binding,)],
            "owner selection rejected")
    terminal = conn.execute("SELECT seq, op, reference FROM terminal").fetchall()
    require(len(terminal) <= 1, "unexpected terminal multiplicity")
    if terminal:
        seq, operation, frame = terminal[0]
        decode(frame, binding, seq, operation)
        return seq, operation, frame
    return None


def read_checked(directory, size, sha, limit):
    require(size <= min(limit, MAX), "result exceeds read ceiling")
    try:
        fd = os.open(OBJECT, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except OSError as exc:
        raise Rejected("accepted object unavailable") from exc
    with os.fdopen(fd, "rb") as source:
        meta = os.fstat(source.fileno())
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_uid == os.geteuid()
                and stat.S_IMODE(meta.st_mode) == 0o400 and meta.st_size == size,
                "accepted object metadata or length differs")
        captured = source.read(size + 1)
    require(len(captured) == size and hashlib.sha256(captured).digest() == sha,
            "accepted object bytes differ")
    return captured


def stage(root, directory, body, expected):
    """Publish one immutable name, without replacing either abandoned or accepted bytes."""
    try:
        os.stat(OBJECT, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        read_checked(directory, *expected, MAX)
        return

    fd, temporary = tempfile.mkstemp(prefix=".staged-", dir=root)
    temporary = Path(temporary).name
    try:
        with os.fdopen(fd, "wb") as target:
            target.write(body)
            target.flush()
            os.fchmod(target.fileno(), 0o400)
            os.fsync(target.fileno())
        os.link(temporary, OBJECT, src_dir_fd=directory, dst_dir_fd=directory,
                follow_symlinks=False)
    finally:
        os.unlink(temporary, dir_fd=directory)
    os.fsync(directory)
    read_checked(directory, *expected, MAX)


def write_terminal(root, binding, operation, body, behavior):
    require(operation == binding[-16:], "operation identity rejected")
    candidate = encode(binding, body)
    expected = decode(candidate, binding, SEQ, operation)
    with private_root(root) as directory, database(root, write=True) as conn:
        conn.execute("BEGIN IMMEDIATE")
        previous = selected_terminal(conn, binding)
        if previous:
            require(previous == (SEQ, operation, candidate), "completion conflicts with accepted reference")
            read_checked(directory, *expected, MAX)
            conn.execute("COMMIT")
            return {"state": "same", "reference_hex": candidate.hex()}
        stage(root, directory, body, expected)
        if behavior == "stage-only":
            conn.execute("ROLLBACK")
            return {"state": "unaccepted"}
        conn.execute("INSERT INTO terminal VALUES (?, ?, ?)", (SEQ, operation, candidate))
        conn.execute("COMMIT")
        if behavior == "lose-ack":
            os._exit(EXIT_LOST_ACK)  # no return, JSON response, or orderly SQLite close
        return {"state": "accepted", "reference_hex": candidate.hex()}


def cold_read(root, binding, limit):
    with private_root(root) as directory, database(root, write=False) as conn:
        conn.execute("BEGIN")
        terminal = selected_terminal(conn, binding)
        require(terminal is not None, "no accepted result")
        seq, operation, frame = terminal
        size, sha = decode(frame, binding, seq, operation)
        body = read_checked(directory, size, sha, limit)
        conn.execute("COMMIT")
        return {"seq": seq, "operation_hex": operation.hex(), "reference_hex": frame.hex(),
                "body_hex": body.hex(), "bytes": size, "sha256": sha.hex()}


def child():
    # Private test workers, not a CLI offered to Proteus clients. The subprocess
    # receives a synthetic approved installation root and a fixture scope selector.
    _, _, kind, root, selector, detail = sys.argv
    binding = BINDING if selector == "same" else (9).to_bytes(16, "big") + BINDING[16:]
    try:
        if kind == "read":
            result = cold_read(Path(root), binding, int(detail))
        else:
            operation = OPERATION if detail != "alternate-op" else BINDING[16:32]
            body = sys.stdin.buffer.read(MAX + 1)
            result = write_terminal(Path(root), binding, operation, body, detail)
        print(json.dumps({"pid": os.getpid(), **result}, sort_keys=True))
        return 0
    except Rejected as exc:
        print(json.dumps({"pid": os.getpid(), "rejected": str(exc)}, sort_keys=True))
        return 2


def run_proof():
    with tempfile.TemporaryDirectory(prefix="p6-private-sqlite-") as temporary:
        root = Path(temporary) / "accepted"
        staged_root = Path(temporary) / "staged-only"
        for installed in [root, staged_root]:
            installed.mkdir(mode=0o700)
            install(installed)
        script = Path(__file__).resolve()

        def call(kind, detail, *, body=b"", selector="same", status=0, selected=root):
            with subprocess.Popen(
                [sys.executable, "-B", str(script), "child", kind, str(selected), selector, str(detail)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ) as process:
                stdout, stderr = process.communicate(body)
                assert process.returncode == status, (process.returncode, status, stdout, stderr)
                if status == EXIT_LOST_ACK:
                    assert stdout == b"" and stderr == b""
                    return {"pid": process.pid, "reaped": True, "response_bytes": 0}
                value = json.loads(stdout)
                assert value["pid"] == process.pid and stderr == b""
                return value

        def denial(kind, detail, expected, **kwargs):
            value = call(kind, detail, status=2, **kwargs)
            assert value["rejected"] == expected and "body_hex" not in value, value

        assert call("write", "stage-only", body=BODY, selected=staged_root)["state"] == "unaccepted"
        assert (staged_root / OBJECT).read_bytes() == BODY
        (staged_root / "self-described-reference.bin").write_bytes(encode(BINDING, BODY))
        denial("read", MAX, "no accepted result", selected=staged_root)
        assert not (root / OBJECT).exists()
        bogus = root / "self-described-reference.bin"
        writer = call("write", "lose-ack", body=BODY, status=EXIT_LOST_ACK)
        # The first successful recovery happens after the writer was reaped.
        # No provider, open writer, body, expected hash, or expected length is passed.
        before_read = [(root / filename).read_bytes() for filename in (DB, OBJECT)]
        reader = call("read", MAX)
        assert before_read == [(root / filename).read_bytes() for filename in (DB, OBJECT)]
        assert writer["pid"] != reader["pid"] and reader["pid"] != os.getpid()
        assert bytes.fromhex(reader["body_hex"]) == BODY
        assert reader["bytes"] == len(BODY) and reader["sha256"] == hashlib.sha256(BODY).hexdigest()
        assert reader["operation_hex"] == OPERATION.hex() and reader["seq"] == SEQ
        assert call("read", len(BODY))["reference_hex"] == reader["reference_hex"]
        denial("read", len(BODY) - 1, "result exceeds read ceiling")
        denial("read", MAX, "owner selection rejected", selector="foreign")
        duplicate = call("write", "ack", body=BODY)
        assert duplicate["state"] == "same" and duplicate["reference_hex"] == reader["reference_hex"]
        denial("write", "ack", "completion conflicts with accepted reference", body=b"!" * len(BODY))
        denial("write", "alternate-op", "operation identity rejected", body=BODY)
        with database(root, write=False) as conn:
            assert conn.execute("SELECT seq, op, reference FROM terminal").fetchall() == [
                (SEQ, OPERATION, bytes.fromhex(reader["reference_hex"]))
            ]

        obj = root / OBJECT
        modified = b"x" * len(BODY)
        obj.chmod(0o600)
        obj.write_bytes(modified)
        obj.chmod(0o400)
        bogus.write_bytes(encode(BINDING, modified))
        denial("read", MAX, "accepted object bytes differ")
        obj.unlink()
        denial("read", MAX, "accepted object unavailable")
        obj.symlink_to(bogus.name)
        denial("read", MAX, "accepted object unavailable")
        print(json.dumps({
            "sqlite": sqlite3.sqlite_version,
            "case": "standalone private synthetic install",
            "writer": writer,
            "reader": reader,
            "duplicate": duplicate,
            "terminal_rows_after_retries": 1,
            "fresh_stage_before_lost_ack": True,
            "accepted_database_and_object_unchanged_by_first_reader": True,
            "negative_cases": [
                "staged with self-described receipt but unaccepted", "over reader cap",
                "foreign owner, same bytes", "same operation with changed body", "other operation",
                "same-length tamper plus forged receipt", "missing object", "symlink object",
            ],
        }, indent=2, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        sys.exit(child())
    assert len(sys.argv) == 1
    run_proof()
