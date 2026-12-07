#!/usr/bin/env python3
"""Explicit offline recovery on an independent, closed SQLite memory copy.

Outputs a NEW database. Never selects, replaces or publishes it to Proteus.
Supports only the pinned original memory_items/FTS contract.
"""
import argparse
import contextlib
import itertools
import os
from pathlib import Path
import sqlite3
import tempfile

# Verbatim DDL from Proteus-modules/context_provider/sqlite-memory/src/lib.rs
FACT = """CREATE TABLE IF NOT EXISTS memory_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT    NOT NULL,
    content    TEXT    NOT NULL,
    metadata   TEXT    NOT NULL DEFAULT '{}',
    created_at INTEGER NOT NULL
)"""
FTS = """CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts
    USING fts5(content, kind, content='memory_items', content_rowid='id')"""
INSERT = """CREATE TRIGGER IF NOT EXISTS memory_items_ai AFTER INSERT ON memory_items BEGIN
    INSERT INTO memory_fts(rowid, content, kind)
    VALUES (new.id, new.content, new.kind);
END"""
DELETE = """CREATE TRIGGER IF NOT EXISTS memory_items_ad AFTER DELETE ON memory_items BEGIN
    INSERT INTO memory_fts(memory_fts, rowid, content, kind)
    VALUES ('delete', old.id, old.content, old.kind);
END"""
INTEGRITY = "INSERT INTO memory_fts(memory_fts,rank) VALUES('integrity-check',1)"
REBUILD = "INSERT INTO memory_fts(memory_fts) VALUES('rebuild')"


class Unsupported(ValueError):
    pass


def catalog(c):
    return {name: (type_, owner, sql) for type_, name, owner, sql in c.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_schema")}


def check_shape(c):
    if any(c.execute("PRAGMA "+key).fetchone() != (0,) for key in ("application_id","user_version")):
        raise Unsupported("unrecognized memory schema version")
    with contextlib.closing(sqlite3.connect(":memory:")) as model:
        for ddl in (FACT,FTS,INSERT,DELETE):
            model.execute(ddl)
        known = catalog(model)
    got = catalog(c)
    if not {"memory_items","sqlite_sequence"} <= got.keys() or any(
            known.get(name) != definition for name,definition in got.items()):
        raise Unsupported("unrecognized memory schema; no changes")
    # Absent virtual table + absent shadow tables, or exactly this FTS5 layout.
    expected = {n for n in known if n == "memory_fts" or n.startswith("memory_fts_")}
    seen = expected & got.keys()
    if seen and seen != expected:
        raise Unsupported("partial FTS5 shadow layout; no changes")
    if c.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise Unsupported("SQLite structural integrity check failed; no changes")
    return known.keys() == got.keys()


def clone_in_transaction(c):
    """Only the caller's private output clone can ever be changed."""
    complete = check_shape(c)
    c.execute("BEGIN IMMEDIATE")
    try:
        if complete:
            try:
                c.execute(INTEGRITY)
            except sqlite3.DatabaseError as err:
                if getattr(err, "sqlite_errorcode", None) != sqlite3.SQLITE_CORRUPT_VTAB:
                    raise
            else:
                c.rollback()
                return False
        for ddl in (FTS,INSERT,DELETE):
            c.execute(ddl)
        c.execute(REBUILD)
        c.execute(INTEGRITY)
        if not check_shape(c):
            raise RuntimeError("final index schema mismatch")
        c.commit()
        return True
    except BaseException:
        c.rollback()
        raise


def same_rows(src, dst):
    missing = object()
    for sql in ("SELECT id,kind,content,metadata,created_at FROM memory_items ORDER BY id",
                "SELECT name,seq FROM sqlite_sequence ORDER BY name,rowid"):
        for a,b in itertools.zip_longest(src.execute(sql),dst.execute(sql),fillvalue=missing):
            if a != b:
                raise RuntimeError("source row or sequence changed")


def repair_copy(source, output):
    source, output = Path(source).resolve(strict=True), Path(output).absolute()
    if os.path.lexists(output):
        raise FileExistsError(output)
    # This witness deliberately rejects WAL, journal sidecars and active stores.
    # "Closed independent copy" is a precondition, not inferred from file locking.
    with source.open("rb") as fd:
        header = fd.read(20)
    if not header.startswith(b"SQLite format 3\0") or header[18:20] != b"\x01\x01" or any(
            os.path.lexists(str(source)+suffix) for suffix in ("-wal","-shm","-journal")):
        raise Unsupported("need an offline rollback-journal SQLite snapshot with no sidecars")
    with contextlib.closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,
                                            isolation_level=None)) as src:
        src.execute("PRAGMA query_only=ON")
        src.execute("BEGIN")
        check_shape(src)  # Reject unknown schema before any output materialization.
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".fts-recovery-") as work:
            temp = Path(work)/"clone.sqlite"
            temp.touch(mode=0o600, exist_ok=False)
            with contextlib.closing(sqlite3.connect(temp,isolation_level=None)) as dst:
                src.backup(dst)
                if not clone_in_transaction(dst):
                    return "healthy-no-output"
                same_rows(src,dst)
            with temp.open("rb") as f:
                os.fsync(f.fileno())
            # Same filesystem; cannot overwrite an existing output even in a race.
            os.link(temp,output)
            return "repaired-copy"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source",type=Path)
    ap.add_argument("new_output",type=Path)
    args = ap.parse_args()
    print(repair_copy(args.source,args.new_output))
