//! Private integration witness, not a public RecordStore RPC or product writer.
use anyhow::{Context, Result, ensure};
use record_store::sqlite_stage::{StageIdentity, StageRecord, verify_stage, write_stage};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    time::{Duration, Instant},
};

const LIMIT: u64 = 16 << 20;
fn read_limited(path: &Path) -> Result<Vec<u8>> {
    ensure!(
        fs::symlink_metadata(path)?.is_file(),
        "expected regular input"
    );
    let mut data = Vec::new();
    File::open(path)?.take(LIMIT + 1).read_to_end(&mut data)?;
    ensure!(data.len() as u64 <= LIMIT, "test input limit");
    Ok(data)
}
fn hex(s: &[u8]) -> String {
    s.iter().map(|b| format!("{b:02x}")).collect()
}
fn sha(bytes: &[u8]) -> String {
    hex(ring::digest::digest(&ring::digest::SHA256, bytes).as_ref())
}
#[derive(Serialize, Deserialize)]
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
fn hold(marker: &Path, release: &Path) {
    let f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(marker)
        .expect("test marker");
    f.sync_all().expect("sync test marker");
    let t = Instant::now();
    while !release.exists() {
        assert!(
            t.elapsed() < Duration::from_secs(25),
            "fixture gate timeout"
        );
        std::thread::sleep(Duration::from_millis(10));
    }
}
fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match args.first().map(String::as_str) {
        Some("write") => {
            ensure!(
                args.len() == 8 || args.len() == 12 && args[8] == "--hold-before",
                "usage: write DB SCOPE LOG INCARNATION EXPORT_SHA EXPORT_JSON NEW_RECEIPT_JSON [--hold-before ROW MARKER RELEASE]"
            );
            let db = Path::new(&args[1]);
            let receipt_file = Path::new(&args[7]);
            ensure!(
                db != receipt_file && !receipt_file.try_exists()?,
                "fresh receipt required"
            );
            let bytes = read_limited(Path::new(&args[6]))?;
            let export_file_sha256 = sha(&bytes);
            ensure!(
                export_file_sha256 == args[5],
                "independent export fingerprint mismatch"
            );
            let mut x: Value = serde_json::from_slice(&bytes)?;
            ensure!(
                x["ordered_projection_version"] == 1,
                "unsupported export version"
            );
            let input = x["rows"].take();
            let rows = input.as_array().context("missing source rows")?;
            let mut source_manifest = x["manifest"].take();
            ensure!(
                source_manifest.is_object()
                    && source_manifest["complete_session"] == false
                    && source_manifest["row_count"].as_u64() == Some(rows.len() as u64),
                "invalid partial source manifest"
            );
            source_manifest["pinned_export_file_sha256"] = json!(export_file_sha256);
            let header = serde_json::to_vec(&source_manifest)?;
            let id = StageIdentity {
                scope: &args[2],
                log_id: &args[3],
                incarnation: &args[4],
                source_manifest: &header,
            };
            let mut encoded = Vec::with_capacity(rows.len());
            let mut seq = 0;
            for row in rows {
                let incoming = row["session_seq"]
                    .as_u64()
                    .context("missing source ordinal")?;
                ensure!(
                    incoming == seq + 1 && row["session_id"] == source_manifest["session_id"],
                    "source attribution or ordering"
                );
                seq = incoming;
                encoded.push((
                    row["record_id"].as_str().context("missing record id")?,
                    serde_json::to_vec(row)?,
                ));
            }
            ensure!(
                seq == source_manifest["source_last_seq"]
                    .as_u64()
                    .context("missing source cutoff")?,
                "source cutoff mismatch"
            );
            let barrier = if args.len() == 12 {
                let n = args[9].parse::<usize>()?;
                ensure!(
                    (2..=rows.len()).contains(&n),
                    "gate needs at least one earlier row"
                );
                Some((n, PathBuf::from(&args[10]), PathBuf::from(&args[11])))
            } else {
                None
            };
            let iter = encoded.iter().enumerate().map(|(i, (key, body))| {
                if let Some((n, marker, release)) = &barrier
                    && i + 1 == *n
                {
                    hold(marker, release);
                }
                StageRecord { key, body }
            });
            let wrote = write_stage(db, &id, iter)?;
            let receipt = Receipt {
                scope: args[2].clone(),
                log_id: args[3].clone(),
                incarnation: args[4].clone(),
                source_manifest,
                export_file_sha256,
                rows: wrote.rows,
                seal_sha256: wrote.seal_sha256,
            };
            let data = serde_json::to_vec(&receipt)?;
            let mut f = OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(receipt_file)?;
            f.write_all(&data)?;
            f.sync_all()?;
            println!("{}", serde_json::to_string(&receipt)?);
        }
        Some("verify" | "extract") => {
            let extract = args[0] == "extract";
            ensure!(
                args.len() == 3,
                "usage: verify|extract DB EXTERNAL_RECEIPT_JSON"
            );
            let receipt: Receipt = serde_json::from_slice(&read_limited(Path::new(&args[2]))?)?;
            let header = serde_json::to_vec(&receipt.source_manifest)?;
            ensure!(
                receipt.source_manifest["pinned_export_file_sha256"] == receipt.export_file_sha256
                    && receipt.source_manifest["row_count"].as_u64() == Some(receipt.rows),
                "receipt manifest mismatch"
            );
            let id = StageIdentity {
                scope: &receipt.scope,
                log_id: &receipt.log_id,
                incarnation: &receipt.incarnation,
                source_manifest: &header,
            };
            let mut extracted = Vec::new();
            let mut last_source = 0;
            let mut total = 0u64;
            let result = verify_stage(
                Path::new(&args[1]),
                &id,
                &receipt.seal_sha256,
                |ordinal, key, bytes| {
                    total = total
                        .checked_add(bytes.len() as u64)
                        .context("byte overflow")?;
                    ensure!(total <= LIMIT, "fixture row byte limit");
                    let row: Value = serde_json::from_slice(bytes)?;
                    let seq = row["session_seq"]
                        .as_u64()
                        .context("missing source sequence")?;
                    ensure!(
                        seq == ordinal
                            && seq == last_source + 1
                            && row["record_id"] == key
                            && row["session_id"] == receipt.source_manifest["session_id"],
                        "cross-domain identity mismatch"
                    );
                    last_source = seq;
                    if extract {
                        extracted.push(row);
                    }
                    Ok(())
                },
            )?;
            ensure!(
                result.rows == receipt.rows && result.seal_sha256 == receipt.seal_sha256,
                "receipt changed"
            );
            if extract {
                // Callback observations remain private until external seal verification above.
                println!(
                    "{}",
                    json!({"manifest":receipt.source_manifest,"rows":extracted})
                );
                return Ok(());
            }
            println!(
                "{}",
                json!({"verified":true,"rows":result.rows,"seal_sha256":result.seal_sha256,
                "last_selected_source_seq":last_source,"complete_session":false})
            );
        }
        _ => anyhow::bail!("expected write, verify or extract"),
    }
    Ok(())
}
