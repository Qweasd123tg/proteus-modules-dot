//! Private prospective activation witness; never a product resolver or writer.
//! Inputs are isolated private copies. The caller independently pins the old
//! closed snapshot and stage receipt, and keeps the staged target immutable.

use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    io::{self, Read, Write},
    path::{Component, Path, PathBuf},
};

use anyhow::{Context, Result, ensure};
use record_store::{
    SlotWriterLease,
    object_io::{atomic_write, bounded_read, digest_hex, sha256_hex, sha256_matches},
    ownership_path,
    sqlite_stage::{StageIdentity, verify_stage},
    sync_directory,
};
use ring::digest::{self, SHA256};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use uuid::Uuid;

const CONTROL_LIMIT: usize = 1 << 20;
const SOURCE_LIMIT: u64 = 512 << 20;
const MAX_SOURCE_FILES: usize = 4_096;

#[derive(Debug, Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
enum Backend {
    Jsonl,
    Sqlite,
}

impl Backend {
    fn journal(self) -> &'static str {
        match self {
            Self::Jsonl => "journal.jsonl",
            Self::Sqlite => "journal.sqlite",
        }
    }
}

#[derive(Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct LegacyControl {
    generation: Uuid,
    #[serde(default)]
    incarnation: Option<Uuid>,
    deleted: bool,
    deletes: BTreeMap<Uuid, DeleteReceipt>,
}

#[derive(Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct DeleteReceipt {
    generation: Uuid,
    session_id: Uuid,
    complete: bool,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Revision {
    session_seq: u64,
    history_revision: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    source_backend: Backend,
    source_session_id: Uuid,
    source_control: LegacyControl,
    source_control_sha256: String,
    source_revision: Revision,
    source_content_sha256: String,
    source_typed_records_sha256: String,
    source_files: BTreeMap<String, String>,
    destination_receipt_sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Receipt {
    scope: String,
    log_id: String,
    incarnation: String,
    source_manifest: Value,
    rows: u64,
    seal_sha256: String,
    export_file_sha256: String,
}

#[derive(Serialize)]
struct Activated<'a> {
    generation: Uuid,
    incarnation: Option<Uuid>,
    deleted: bool,
    deletes: &'a BTreeMap<Uuid, DeleteReceipt>,
    migration_activation: Activation<'a>,
}

#[derive(Serialize)]
struct Activation<'a> {
    version: u8,
    state: &'static str,
    plan_sha256: &'a str,
    source_session_id: Uuid,
    source_generation: Uuid,
    source_revision: &'a Revision,
    source_content_sha256: &'a str,
    source_typed_records_sha256: &'a str,
    destination_scope: &'a str,
    destination_log_id: &'a str,
    destination_incarnation: &'a str,
    destination_seal_sha256: &'a str,
    destination_receipt_sha256: &'a str,
}

fn main() -> Result<()> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    let [flag, root, slot, plan_path, plan_sha, db, receipt_path] = args.as_slice() else {
        anyhow::bail!(
            "usage: --offline-fixture ROOT SOURCE_SLOT PLAN_JSON PLAN_SHA256 DEST_DB DEST_RECEIPT_JSON"
        );
    };
    ensure!(
        flag == "--offline-fixture",
        "only an isolated fixture is supported"
    );
    let root = Path::new(root);
    let slot = Path::new(slot);
    let plan_path = Path::new(plan_path);
    let db = Path::new(db);
    let receipt_path = Path::new(receipt_path);
    require_private_root(root)?;
    ensure!(
        slot != root && slot.starts_with(root) && slot.is_dir() && slot.canonicalize()? == slot,
        "source slot must be a canonical fixture child directory"
    );
    let candidates = [plan_path, db, receipt_path];
    ensure!(
        candidates.iter().collect::<BTreeSet<_>>().len() == candidates.len(),
        "fixture inputs must be distinct paths"
    );
    for path in candidates {
        ensure!(
            path.starts_with(root) && !path.starts_with(slot),
            "proof material must be inside the fixture, outside the source slot"
        );
        regular(path)?;
    }
    let raw_plan = bounded_read(plan_path, CONTROL_LIMIT)?;
    ensure!(
        sha256_matches(&raw_plan, plan_sha),
        "external plan digest mismatch"
    );
    let plan: Plan = serde_json::from_slice(&raw_plan)?;
    validate_plan(&plan, slot)?;
    let raw_receipt = bounded_read(receipt_path, CONTROL_LIMIT)?;
    ensure!(
        sha256_matches(&raw_receipt, &plan.destination_receipt_sha256),
        "destination receipt digest mismatch"
    );
    let receipt: Receipt = serde_json::from_slice(&raw_receipt)?;
    let marker = activation_marker(&plan, &receipt, plan_sha)?;

    let parent = slot.parent().context("missing source slot parent")?;
    let name = slot
        .file_name()
        .and_then(|s| s.to_str())
        .context("invalid slot basename")?;
    let control = parent.join(format!(".{name}.storage-control.json"));
    ensure!(
        candidates.iter().all(|p| *p != control),
        "proof input aliases source control"
    );
    // Absence is allowed only for the diagnostic lock; the source control
    // itself must already exist. Check inode kind before the stock primitive.
    let lock = ownership_path(slot)?;
    ensure!(
        candidates.iter().all(|p| *p != lock),
        "proof input aliases source lock"
    );
    match fs::symlink_metadata(&lock) {
        Ok(_) => regular(&lock)?,
        Err(e) if e.kind() == io::ErrorKind::NotFound => {}
        Err(e) => return Err(e.into()),
    }
    let lease = SlotWriterLease::acquire_slot(slot)?;
    regular(&control)?;
    let old = bounded_read(&control, CONTROL_LIMIT)?;
    let retry = old == marker;
    if !retry {
        ensure!(
            sha256_matches(&old, &plan.source_control_sha256)
                && serde_json::from_slice::<LegacyControl>(&old)
                    .is_ok_and(|parsed| parsed == plan.source_control),
            "source control changed or conflicts with activation"
        );
    }
    verify_source(slot, &plan)?;
    verify_destination(db, &plan, &receipt)?;
    ensure!(
        bounded_read(&control, CONTROL_LIMIT)? == old,
        "source control changed under lease"
    );
    if retry {
        // A prior write might have reached rename before returning its
        // directory-sync ACK. Reassert durability without replacing the inode.
        File::open(&control)?.sync_all()?;
        sync_directory(parent)?;
    } else {
        atomic_write(&control, &marker)?;
    }
    drop(lease);
    let stdout = io::stdout();
    let mut out = stdout.lock();
    serde_json::to_writer(
        &mut out,
        &json!({
            "outcome": if retry { "already_activated" } else { "activated" },
            "control_sha256": sha256_hex(&marker),
            "plan_sha256": plan_sha,
            "destination_seal_sha256": receipt.seal_sha256,
            "route_cutover_validated": false,
            "new_writer_validated": false,
        }),
    )?;
    out.write_all(b"\n")?;
    out.flush()?;
    Ok(())
}

fn validate_plan(plan: &Plan, slot: &Path) -> Result<()> {
    let expected_slot = format!("{:010}", plan.source_session_id.as_u128() % 10_000_000_000);
    ensure!(
        !plan.source_session_id.is_nil()
            && slot.file_name().and_then(|s| s.to_str()) == Some(&expected_slot)
            && !plan.source_control.generation.is_nil()
            && !plan.source_control.deleted
            && plan
                .source_control
                .incarnation
                .is_none_or(|id| !id.is_nil()),
        "invalid active source slot identity"
    );
    ensure!(
        [
            plan.source_control_sha256.as_str(),
            &plan.source_content_sha256,
            &plan.source_typed_records_sha256,
            &plan.destination_receipt_sha256
        ]
        .into_iter()
        .all(is_digest)
            && plan.source_revision.session_seq > 0,
        "invalid pinned source or receipt fingerprint"
    );
    ensure!(
        plan.source_files.len() <= MAX_SOURCE_FILES
            && plan.source_files.contains_key("session.json")
            && plan
                .source_files
                .contains_key(plan.source_backend.journal())
            && ![
                "journal.sqlite-wal",
                "journal.sqlite-shm",
                "journal.sqlite-journal"
            ]
            .iter()
            .any(|s| plan.source_files.contains_key(*s))
            && plan.source_files.iter().all(|(name, hash)| {
                let path = Path::new(name);
                !name.is_empty()
                    && path.components().all(|c| matches!(c, Component::Normal(_)))
                    && is_digest(hash)
            }),
        "invalid closed source file manifest"
    );
    Ok(())
}

fn activation_marker(plan: &Plan, receipt: &Receipt, plan_sha: &str) -> Result<Vec<u8>> {
    let dest = Uuid::parse_str(&receipt.incarnation)?;
    ensure!(
        !dest.is_nil()
            && dest != plan.source_control.generation
            && Some(dest) != plan.source_control.incarnation,
        "destination must have a fresh incarnation"
    );
    let marker = serde_json::to_vec(&Activated {
        generation: plan.source_control.generation,
        incarnation: plan.source_control.incarnation,
        deleted: plan.source_control.deleted,
        deletes: &plan.source_control.deletes,
        migration_activation: Activation {
            version: 1,
            state: "activated_fixture",
            plan_sha256: plan_sha,
            source_session_id: plan.source_session_id,
            source_generation: plan.source_control.generation,
            source_revision: &plan.source_revision,
            source_content_sha256: &plan.source_content_sha256,
            source_typed_records_sha256: &plan.source_typed_records_sha256,
            destination_scope: &receipt.scope,
            destination_log_id: &receipt.log_id,
            destination_incarnation: &receipt.incarnation,
            destination_seal_sha256: &receipt.seal_sha256,
            destination_receipt_sha256: &plan.destination_receipt_sha256,
        },
    })?;
    ensure!(
        marker.len() <= CONTROL_LIMIT,
        "activation control byte limit"
    );
    Ok(marker)
}

fn verify_source(slot: &Path, plan: &Plan) -> Result<()> {
    let mut pending = vec![slot.to_owned()];
    let mut seen = BTreeSet::new();
    let mut remaining = SOURCE_LIMIT;
    let mut entries = 0;
    while let Some(dir) = pending.pop() {
        for entry in fs::read_dir(dir)? {
            let entry = entry?;
            entries += 1;
            ensure!(
                entries <= MAX_SOURCE_FILES * 2,
                "fixture source tree entry budget"
            );
            let path = entry.path();
            let kind = entry.file_type()?;
            if kind.is_dir() {
                pending.push(path);
                continue;
            }
            regular(&path)?;
            let name = path
                .strip_prefix(slot)?
                .to_str()
                .context("non-UTF8 source fixture path")?;
            if matches!(plan.source_backend, Backend::Sqlite) {
                let shape = entry.metadata()?;
                match name {
                    "journal.sqlite-wal" => {
                        ensure!(shape.len() == 0, "old SQLite WAL is not empty");
                        continue;
                    }
                    "journal.sqlite-shm" => {
                        ensure!(
                            shape.len() <= 1 << 20,
                            "old SQLite SHM exceeds lock-page cap"
                        );
                        continue;
                    }
                    "journal.sqlite-journal" => {
                        anyhow::bail!("old SQLite rollback journal present")
                    }
                    _ => {}
                }
            }
            let expected = plan
                .source_files
                .get(name)
                .context("unpinned source file")?;
            ensure!(
                file_digest(&path, &mut remaining)? == *expected,
                "source file digest mismatch: {name}"
            );
            seen.insert(name.to_owned());
        }
    }
    ensure!(
        seen.len() == plan.source_files.len(),
        "pinned source file is missing"
    );
    let metadata: Value =
        serde_json::from_slice(&bounded_read(&slot.join("session.json"), CONTROL_LIMIT)?)?;
    ensure!(
        metadata["session_id"] == plan.source_session_id.to_string(),
        "source metadata identity mismatch"
    );
    Ok(())
}

fn verify_destination(db: &Path, plan: &Plan, receipt: &Receipt) -> Result<()> {
    let m = &receipt.source_manifest;
    ensure!(
        m["session_id"] == plan.source_session_id.to_string()
            && m["source_last_seq"] == plan.source_revision.session_seq
            && m["source_history_revision"] == plan.source_revision.history_revision
            && m["typed_records_sha256"] == plan.source_typed_records_sha256
            && m["pinned_export_file_sha256"] == receipt.export_file_sha256
            && m["complete_session"] == false
            && m["row_count"] == receipt.rows
            && receipt.rows == plan.source_revision.session_seq
            && is_digest(&receipt.export_file_sha256),
        "destination manifest differs from pinned source"
    );
    let manifest = serde_json::to_vec(m)?;
    let id = StageIdentity {
        scope: &receipt.scope,
        log_id: &receipt.log_id,
        incarnation: &receipt.incarnation,
        source_manifest: &manifest,
    };
    let mut hashes = digest::Context::new(&SHA256);
    let stored = verify_stage(db, &id, &receipt.seal_sha256, |seq, key, body| {
        let row: Value = serde_json::from_slice(body)?;
        ensure!(
            row["session_id"] == m["session_id"]
                && row["session_seq"] == seq
                && row["record_id"] == key,
            "sealed destination row attribution differs"
        );
        let hash = row["source_record_sha256"]
            .as_str()
            .filter(|s| is_digest(s))
            .context("sealed destination row lacks source fingerprint")?;
        hashes.update(hash.as_bytes());
        Ok(())
    })?;
    ensure!(
        stored.rows == receipt.rows
            && digest_hex(hashes.finish()) == plan.source_typed_records_sha256,
        "sealed destination source-prefix digest mismatch"
    );
    Ok(())
}

fn file_digest(path: &Path, remaining: &mut u64) -> Result<String> {
    let mut input = File::open(path)?.take(remaining.saturating_add(1));
    let mut buf = [0; 16 * 1024];
    let mut digest = digest::Context::new(&SHA256);
    loop {
        let n = input.read(&mut buf)?;
        if n == 0 {
            break;
        }
        *remaining = remaining
            .checked_sub(n as u64)
            .context("source digest byte limit")?;
        digest.update(&buf[..n]);
    }
    Ok(digest_hex(digest.finish()))
}

fn is_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn require_private_root(root: &Path) -> Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let meta = fs::symlink_metadata(root)?;
        ensure!(
            root.is_absolute()
                && root.canonicalize()? == root
                && meta.is_dir()
                && meta.permissions().mode() & 0o077 == 0,
            "fixture root must be a canonical private directory"
        );
        Ok(())
    }
    #[cfg(not(unix))]
    anyhow::bail!("fixture requires Unix path controls")
}

fn regular(path: &Path) -> Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let meta = fs::symlink_metadata(path)?;
        ensure!(
            path.is_absolute()
                && path.canonicalize()? == path
                && meta.is_file()
                && meta.nlink() == 1,
            "expected a canonical single-linked regular file"
        );
        Ok(())
    }
    #[cfg(not(unix))]
    anyhow::bail!("fixture requires Unix file controls")
}
