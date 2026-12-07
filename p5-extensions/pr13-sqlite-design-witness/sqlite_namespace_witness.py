"""Test-only private configuration row and generation-fenced reads in SQLite."""
import multiprocessing as mp
import sqlite3
import tempfile
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

CTX = mp.get_context("spawn")
PRIMARY = ("workspace-1", "outline", "display-preferences")
SIBLING = ("workspace-2", "outline", "display-preferences")
REPLACEMENT = ("workspace-1", "replacement-outline", "display-preferences")
SCHEMA = """
CREATE TABLE private_state (
    scope TEXT NOT NULL,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    generation INTEGER NOT NULL CHECK (generation > 0),
    revision INTEGER NOT NULL CHECK (revision > 0),
    columns INTEGER NOT NULL CHECK (columns > 0),
    wrap INTEGER,
    CHECK ((version = 1 AND wrap IS NULL)
        OR (version = 2 AND wrap IS NOT NULL AND wrap IN (0, 1))),
    PRIMARY KEY (scope, owner, name)
) STRICT
"""
SEED = (1, 4, 20, 80, None)  # schema version, generation, revision, columns, wrap
EDIT = (1, 4, 21, 100, None)
MIGRATED = (2, 5, 22, 100, 1)
RECREATED = (1, 6, 23, 90, None)
OTHER = (1, 4, 90, 110, None)


@dataclass(frozen=True)
class Handle:
    namespace: tuple[str, str, str]
    version: int
    generation: int


def bind_for_fixture(db, namespace, version):
    # The caller here is the proof controller. Inputs stand for a binding
    # admitted by an authority; SQLite does not authenticate their source.
    row = db.execute(
        """SELECT generation FROM private_state
           WHERE scope = ? AND owner = ? AND name = ? AND version = ?""",
        (*namespace, version),
    ).fetchone()
    return None if row is None else Handle(namespace, version, row[0])


def read(db, handle):
    # One persisted row holds both the fence and the returned revision/value.
    return db.execute(
        """SELECT revision, columns, wrap FROM private_state
           WHERE scope = ? AND owner = ? AND name = ?
             AND version = ? AND generation = ?""",
        (*handle.namespace, handle.version, handle.generation),
    ).fetchone()


def write_fixture(path, row, seed=False):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if seed:
            db.execute(SCHEMA)
            db.executemany(
                "INSERT INTO private_state VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(*PRIMARY, *row), (*SIBLING, *OTHER)],
            )
        else:
            updated = db.execute(
                """UPDATE private_state
                   SET version = ?, generation = ?, revision = ?, columns = ?, wrap = ?
                   WHERE scope = ? AND owner = ? AND name = ?""",
                (*row, *PRIMARY),
            )
            assert updated.rowcount == 1
    # The spawned process exits after SQLite commits and the connection closes.


def inspect_reopened(path, version, retained, send):
    with send, closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        handle = bind_for_fixture(db, PRIMARY, version)
        sibling = bind_for_fixture(db, SIBLING, 1)
        send.send((
            handle,
            read(db, handle),
            [read(db, old) for old in retained],
            read(db, sibling),
            bind_for_fixture(db, PRIMARY, 3 - version),
            bind_for_fixture(db, REPLACEMENT, version),
        ))


def wait(process):
    process.join(10)
    if process.is_alive():
        process.terminate()
        process.join()
        raise RuntimeError("fixture process timed out")
    assert process.exitcode == 0, process.exitcode


def commit_then_reopen(path, row, retained=(), seed=False):
    writer = CTX.Process(target=write_fixture, args=(path, row, seed))
    writer.start()
    wait(writer)
    receiver, sender = CTX.Pipe(duplex=False)
    reader = CTX.Process(target=inspect_reopened, args=(path, row[0], retained, sender))
    reader.start()
    try:
        with sender, receiver:
            sender.close()
            if not receiver.poll(10):
                raise RuntimeError("reader did not return a snapshot")
            result = receiver.recv()
    finally:
        wait(reader)
    handle, value, prior_reads, sibling, wrong_version, wrong_owner = result
    assert handle == Handle(PRIMARY, row[0], row[1])
    assert value == row[2:]
    assert sibling == OTHER[2:]
    assert wrong_version is None and wrong_owner is None
    return handle, prior_reads


def main():
    if not __debug__:
        raise RuntimeError("run this witness without -O")
    print(f"SQLite {sqlite3.sqlite_version}", flush=True)
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
        path = Path(tmp) / "fixture.sqlite3"
        old, _ = commit_then_reopen(path, SEED, seed=True)
        current, prior = commit_then_reopen(path, EDIT, (old,))
        assert current == old and prior == [EDIT[2:]]
        print("same-schema edit: retained handle read revision 21")

        migrated, prior = commit_then_reopen(path, MIGRATED, (old,))
        assert prior == [None]
        print("schema migration: V1 handle rejected; V2 read revision 22")

        _, prior = commit_then_reopen(path, RECREATED, (old, migrated))
        assert prior == [None, None]
        print("same-version ABA: old V1 and V2 handles rejected; fresh V1 read revision 23")
        print("sibling namespace unchanged through four commits; wrong owner/version denied")
    print("4 writer exits + 4 independent read-only reopens passed")


if __name__ == "__main__":
    main()
