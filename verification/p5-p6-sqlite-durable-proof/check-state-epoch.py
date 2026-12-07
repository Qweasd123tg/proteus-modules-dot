"""PR-13 SQLite lab: no Proteus API, arbitrary paths, or production grants."""

from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest


class Denied(Exception):
    pass


class Conflict(Exception):
    pass


@dataclass(frozen=True)
class InstallerRecord:
    owner: str
    export: str
    epoch: int

    def key(self):
        return self.owner, self.export, self.epoch


@dataclass(frozen=True)
class Lease:
    # This constructor is used only by the trusted installer fixture.
    record: InstallerRecord


@contextmanager
def writer(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def open_existing(path):
    return sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None)


def install(db, record):
    with writer(db):
        db.execute("""
            CREATE TABLE state(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                owner TEXT NOT NULL, export TEXT NOT NULL,
                epoch INTEGER NOT NULL CHECK(epoch>0), revision INTEGER NOT NULL,
                value INTEGER NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE receipts(
                owner TEXT NOT NULL, export TEXT NOT NULL, epoch INTEGER NOT NULL,
                operation TEXT NOT NULL, expected INTEGER NOT NULL, delta INTEGER NOT NULL,
                revision INTEGER NOT NULL, value INTEGER NOT NULL,
                PRIMARY KEY(owner, export, epoch, operation)
            )
        """)
        db.execute("INSERT INTO state VALUES(1, ?, ?, ?, 0, 0)", record.key())


def selected_record(db):
    row = db.execute("SELECT owner, export, epoch FROM state WHERE singleton=1").fetchone()
    if row is None:
        raise Denied("owner record missing")
    return InstallerRecord(*row)


def issue(db, approved_record, admitted_export):
    # Both inputs come from the host-side fixture, not from a counter request.
    if (
        approved_record is None
        or admitted_export != approved_record.export
        or approved_record != selected_record(db)
    ):
        raise Denied("owner not explicitly approved for this export and epoch")
    # A later write must still fence against changes since this observation.
    return Lease(approved_record)


def migrate(db, approved_record):
    next_record = replace(approved_record, epoch=approved_record.epoch + 1)
    with writer(db):
        rows = db.execute("""
            UPDATE state SET epoch=?
            WHERE singleton=1 AND owner=? AND export=? AND epoch=?
        """, (next_record.epoch, *approved_record.key())).rowcount
        if rows != 1:
            raise Denied("previous epoch no longer selected")
        # Same counter representation in this lab; no revision bump or data copy.
    return next_record


def bump(db, lease, admitted_export, operation, expected, delta):
    if lease is None or lease.record.export != admitted_export:
        raise Denied("lease not bound to this export")
    if not 0 <= expected <= 64 or not -1024 <= delta <= 1024:
        raise Conflict("request exceeds counter limits")
    owner = lease.record
    with writer(db):
        if selected_record(db) != owner:
            raise Denied("revoked owner or epoch")
        # Fence first, even for an exact retry. An older epoch cannot fetch ACKs.
        receipt = db.execute("""
            SELECT expected, delta, revision, value FROM receipts
            WHERE owner=? AND export=? AND epoch=? AND operation=?
        """, (*owner.key(), operation)).fetchone()
        if receipt is not None:
            old_expected, old_delta, revision, value = receipt
            if (expected, delta) != (old_expected, old_delta):
                raise Conflict("operation ID already used")
            ack = revision, value
        else:
            row = db.execute("""
                UPDATE state SET revision=revision+1, value=value+?
                WHERE singleton=1 AND owner=? AND export=? AND epoch=?
                  AND revision=? AND revision<64
                RETURNING revision, value
            """, (delta, *owner.key(), expected)).fetchone()
            if row is None:
                raise Conflict("revision or receipt quota")
            db.execute("INSERT INTO receipts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (*owner.key(), operation, expected, delta, *row))
            ack = row
    return ack


class DurableEpochWitness(unittest.TestCase):
    def test_fence_live_lease_before_ack_or_write_and_reissue_after_reopen(self):
        with TemporaryDirectory(prefix="proteus-private-state-epoch-") as root:
            path = Path(root).resolve() / "counter.sqlite"
            owner = InstallerRecord("synthetic-implementation", "fixture.counter", 1)
            sibling = "fixture.sibling"
            with closing(sqlite3.connect(path, isolation_level=None)) as installer:
                install(installer, owner)
                with closing(open_existing(path)) as old:
                    with self.assertRaises(Denied):
                        issue(old, None, owner.export)
                    lease = issue(old, owner, owner.export)
                    self.assertEqual(bump(old, lease, owner.export, "op", 0, 3), (1, 3))

                    # Installer edits the durable record using a second
                    # connection while the old connection and lease stay alive.
                    current = migrate(installer, owner)
                    self.assertEqual(installer.execute(
                        "SELECT revision, value FROM state"
                    ).fetchone(), (1, 3))
                    before = path.read_bytes()
                    old_changes = old.total_changes
                    with self.assertRaisesRegex(Denied, "revoked"):
                        bump(old, lease, owner.export, "op", 0, 3)
                    with self.assertRaisesRegex(Denied, "revoked"):
                        bump(old, lease, owner.export, "stale-new-op", 1, 99)
                    with self.assertRaises(Denied):
                        issue(old, owner, owner.export)
                    with self.assertRaises(Denied):
                        issue(old, current, sibling)
                    self.assertEqual(old.total_changes, old_changes)
                    self.assertEqual(path.read_bytes(), before)

                    good = issue(installer, current, current.export)
                    with self.assertRaises(Denied):
                        bump(installer, good, sibling, "op", 1, 99)
                    self.assertEqual(path.read_bytes(), before)

                    # Test-only failure after the row CAS, before its receipt.
                    # This trigger is connection-local and not product logic.
                    installer.execute("""
                        CREATE TEMP TRIGGER fail_lab_receipt
                        BEFORE INSERT ON main.receipts
                        WHEN NEW.operation = 'rollback-control'
                        BEGIN SELECT RAISE(ABORT, 'isolated fixture abort'); END
                    """)
                    with self.assertRaisesRegex(sqlite3.IntegrityError, "fixture abort"):
                        bump(installer, good, current.export, "rollback-control", 1, 5)
                    self.assertEqual(path.read_bytes(), before)

                    # The same operation ID is independent in the new epoch.
                    self.assertEqual(
                        bump(installer, good, current.export, "op", 1, 5), (2, 8)
                    )
                    after = path.read_bytes()
                    self.assertEqual(
                        bump(installer, good, current.export, "op", 1, 5), (2, 8)
                    )
                    with self.assertRaisesRegex(Conflict, "already used"):
                        bump(installer, good, current.export, "op", 1, 7)
                    with self.assertRaisesRegex(Conflict, "revision"):
                        bump(installer, good, current.export, "other", 1, 5)
                    self.assertEqual(path.read_bytes(), after)

            with closing(open_existing(path)) as reopened:
                with self.assertRaises(Denied):
                    issue(reopened, owner, owner.export)
                with self.assertRaises(Denied):
                    issue(reopened, None, current.export)
                cold = issue(reopened, current, current.export)
                self.assertEqual(bump(reopened, cold, current.export, "op", 1, 5), (2, 8))
                self.assertEqual(reopened.execute(
                    "SELECT epoch, revision, value FROM state"
                ).fetchall(), [(2, 2, 8)])
                self.assertEqual(reopened.execute(
                    "SELECT epoch, operation, expected, revision FROM receipts ORDER BY epoch"
                ).fetchall(), [(1, "op", 0, 1), (2, "op", 1, 2)])


if __name__ == "__main__":
    unittest.main()
