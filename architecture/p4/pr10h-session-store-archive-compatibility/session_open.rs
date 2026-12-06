//! Exercise the actual SessionStore cold-open/validation path without an AppServer.
use anyhow::{Result, ensure};
use proteus_contracts::contracts::storage_value_etag;
use proteus_core::core::{AppConfig, SessionStore, configured_session_storage};
use proteus_session_semantics::history_message_sha256;
use ring::digest::{Context, SHA256};
use serde_json::json;
use std::path::PathBuf;
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}
#[tokio::main(worker_threads = 2)]
async fn main() -> Result<()> {
    let args: Vec<PathBuf> = std::env::args_os().skip(1).map(PathBuf::from).collect();
    ensure!(
        args.len() == 3 && args.iter().all(|p| p.is_absolute()),
        "expected CONFIG_JSON WORKSPACE_ABS SESSION_DIR_ABS"
    );
    let config = AppConfig::load(Some(&args[0])).await?;
    let service = configured_session_storage(&config, &args[1])?;
    let store = SessionStore::open(service, args[2].clone())?;
    let (projection, snapshot) = store.load_projection_with_snapshot()?;
    ensure!(
        store.session_id() == snapshot.session.session_id
            && projection.history_revision == snapshot.revision.history_revision
            && projection.records.len() as u64 == snapshot.revision.session_seq,
        "ordinary projection differs from the pinned snapshot boundary"
    );
    let mut history = Context::new(&SHA256);
    for message in &projection.history {
        history.update(&history_message_sha256(message)?);
    }
    let mut journal = Context::new(&SHA256);
    for record in &projection.records {
        journal.update(storage_value_etag(&serde_json::to_value(record)?)?.as_bytes());
    }
    println!(
        "{}",
        json!({
            "session_id":store.session_id(),
            "source_last_seq":snapshot.revision.session_seq,
            "history_revision":projection.history_revision,
            "messages":projection.history,
            "ordered_history_sha256":hex(history.finish().as_ref()),
            "typed_records_sha256":hex(journal.finish().as_ref()),
            "unsettled_turns":projection.unsettled_turns.len(),
            "unresolved_tool_calls":projection.unresolved_tool_calls.len()
        })
    );
    Ok(())
}
