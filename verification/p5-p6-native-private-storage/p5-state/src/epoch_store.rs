use std::{
    path::Path,
    sync::{Arc, Weak},
    time::Duration,
};

use rusqlite::{Connection, OpenFlags, OptionalExtension, TransactionBehavior, params};

const APP_ID: i64 = 0x5053_5445;
const FORMAT: i64 = 1;
const MAX_RECEIPTS: i64 = 64;

#[derive(Clone, Debug, PartialEq, Eq)]
struct Export {
    slot: String,
    module: String,
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct Owner {
    instance: String,
    export: Export,
    epoch: i64,
}

#[derive(Debug)]
struct Lease {
    owner: Owner,
    issuer: Weak<()>,
}

#[derive(Debug)]
enum Rejected {
    NoLease,
    WrongExport,
    WrongIssuer,
    Revoked,
    WrongFormat,
    Bounds,
    OperationConflict,
    RevisionConflictOrQuota,
    Sql(rusqlite::Error),
}

type Result<T> = std::result::Result<T, Rejected>;

impl From<rusqlite::Error> for Rejected {
    fn from(error: rusqlite::Error) -> Self {
        Self::Sql(error)
    }
}

#[derive(Clone, Copy)]
struct Bump<'a> {
    operation: &'a str,
    expected: i64,
    delta: i64,
}

#[derive(Debug, PartialEq, Eq)]
struct Ack {
    revision: i64,
    value: i64,
}

struct Store {
    db: Connection,
    issuer: Arc<()>,
}

impl Store {
    // Path and provisioning belong to the installer, not to a worker request.
    fn install(db: &mut Connection, approved: &Owner) -> Result<()> {
        let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        tx.execute_batch(
            "CREATE TABLE state (
                singleton INTEGER PRIMARY KEY CHECK (singleton=1),
                owner TEXT NOT NULL, slot TEXT NOT NULL, module TEXT NOT NULL,
                epoch INTEGER NOT NULL CHECK (epoch>0),
                revision INTEGER NOT NULL, value INTEGER NOT NULL
             );
             CREATE TABLE receipts (
                owner TEXT NOT NULL, slot TEXT NOT NULL, module TEXT NOT NULL,
                epoch INTEGER NOT NULL, op TEXT NOT NULL, expected INTEGER NOT NULL,
                delta INTEGER NOT NULL, revision INTEGER NOT NULL, value INTEGER NOT NULL,
                PRIMARY KEY (owner, slot, module, epoch, op)
             );",
        )?;
        tx.execute(
            "INSERT INTO state VALUES(1, ?1, ?2, ?3, ?4, 0, 0)",
            params![
                approved.instance,
                approved.export.slot,
                approved.export.module,
                approved.epoch
            ],
        )?;
        tx.pragma_update(None, "application_id", APP_ID)?;
        tx.pragma_update(None, "user_version", FORMAT)?;
        tx.commit()?;
        Ok(())
    }

    fn open_existing(path: &Path) -> Result<Self> {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.busy_timeout(Duration::from_secs(2))?;
        let app: i64 = db.pragma_query_value(None, "application_id", |row| row.get(0))?;
        let format: i64 = db.pragma_query_value(None, "user_version", |row| row.get(0))?;
        if app != APP_ID || format != FORMAT {
            return Err(Rejected::WrongFormat);
        }
        Ok(Self {
            db,
            issuer: Arc::new(()),
        })
    }

    // The caller supplies the approved installed owner and the trusted
    // invocation export. Neither is part of the Bump payload.
    fn issue(&self, approval: Option<&Owner>, admitted_export: &Export) -> Result<Lease> {
        let owner = approval.ok_or(Rejected::NoLease)?;
        if &owner.export != admitted_export {
            return Err(Rejected::WrongExport);
        }
        if owner != &read_owner(&self.db)? {
            return Err(Rejected::Revoked);
        }
        Ok(Lease {
            owner: owner.clone(),
            issuer: Arc::downgrade(&self.issuer),
        })
    }

    fn bump(
        &mut self,
        lease: Option<&Lease>,
        admitted_export: &Export,
        request: Bump<'_>,
    ) -> Result<Ack> {
        let lease = lease.ok_or(Rejected::NoLease)?;
        let owner = &lease.owner;
        if &owner.export != admitted_export {
            return Err(Rejected::WrongExport);
        }
        if !lease.issuer.ptr_eq(&Arc::downgrade(&self.issuer)) {
            return Err(Rejected::WrongIssuer);
        }
        if request.operation.len() != 32
            || !request
                .operation
                .bytes()
                .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
            || !(0..=MAX_RECEIPTS).contains(&request.expected)
            || !(-1024..=1024).contains(&request.delta)
        {
            return Err(Rejected::Bounds);
        }

        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        // Acquire the writer lock before checking the durable owner record. A
        // rotation cannot slip between this check, the row CAS and receipt.
        if owner != &read_owner(&tx)? {
            return Err(Rejected::Revoked);
        }
        let receipt = tx
            .query_row(
                "SELECT expected, delta, revision, value FROM receipts
             WHERE owner=?1 AND slot=?2 AND module=?3 AND epoch=?4 AND op=?5",
                params![
                    owner.instance,
                    owner.export.slot,
                    owner.export.module,
                    owner.epoch,
                    request.operation
                ],
                |row| {
                    Ok((
                        row.get::<_, i64>(0)?,
                        row.get::<_, i64>(1)?,
                        read_ack(row, 2)?,
                    ))
                },
            )
            .optional()?;

        let ack = if let Some((expected, delta, old)) = receipt {
            if (expected, delta) != (request.expected, request.delta) {
                return Err(Rejected::OperationConflict);
            }
            old
        } else {
            // revision never resets on epoch rotation. With bounded deltas
            // and at most 64 writes, conversion cannot overflow the counter.
            let updated = tx
                .query_row(
                    "UPDATE state SET revision=revision+1, value=value+?1
                 WHERE singleton=1 AND owner=?2 AND slot=?3 AND module=?4 AND epoch=?5
                   AND revision=?6 AND revision<?7 RETURNING revision, value",
                    params![
                        request.delta,
                        owner.instance,
                        owner.export.slot,
                        owner.export.module,
                        owner.epoch,
                        request.expected,
                        MAX_RECEIPTS
                    ],
                    |row| read_ack(row, 0),
                )
                .optional()?
                .ok_or(Rejected::RevisionConflictOrQuota)?;

            tx.execute(
                "INSERT INTO receipts VALUES(?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)",
                params![
                    owner.instance,
                    owner.export.slot,
                    owner.export.module,
                    owner.epoch,
                    request.operation,
                    request.expected,
                    request.delta,
                    updated.revision,
                    updated.value
                ],
            )?;
            updated
        };
        tx.commit()?;
        Ok(ack)
    }
}

// Explicit installer-side operation. Sample changes only the fence, not the
// counter representation. Runtime workers never invoke it.
fn rotate_epoch(installer: &mut Connection, old: &Owner) -> Result<Owner> {
    let epoch = old.epoch.checked_add(1).ok_or(Rejected::Bounds)?;
    let tx = installer.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let rows = tx.execute(
        "UPDATE state SET epoch=?1
         WHERE singleton=1 AND owner=?2 AND slot=?3 AND module=?4 AND epoch=?5",
        params![
            epoch,
            old.instance,
            old.export.slot,
            old.export.module,
            old.epoch
        ],
    )?;
    if rows != 1 {
        return Err(Rejected::Revoked);
    }
    tx.commit()?;
    Ok(Owner {
        epoch,
        ..old.clone()
    })
}

fn read_owner(db: &Connection) -> Result<Owner> {
    db.query_row(
        "SELECT owner, slot, module, epoch FROM state WHERE singleton=1",
        [],
        |row| {
            Ok(Owner {
                instance: row.get(0)?,
                export: Export {
                    slot: row.get(1)?,
                    module: row.get(2)?,
                },
                epoch: row.get(3)?,
            })
        },
    )
    .optional()?
    .ok_or(Rejected::Revoked)
}

fn read_ack(row: &rusqlite::Row<'_>, offset: usize) -> rusqlite::Result<Ack> {
    Ok(Ack {
        revision: row.get(offset)?,
        value: row.get(offset + 1)?,
    })
}

mod tests;
