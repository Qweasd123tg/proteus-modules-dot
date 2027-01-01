//! Lab-only example. Use the stock SessionStore and native Conversation worker.
use anyhow::{Result, ensure};
use proteus_contracts::{
    contracts::ExecutionAttribution,
    domain::{AgentOutput, AgentTask, ToolCall, ToolResult, new_execution_id, new_session_id,
        new_thread_id, new_turn_id},
    model_standard::{CanonicalMessage, ContentPart, MessageRole},
};
use proteus_core::core::{JournalEntry, JournalProjection, JournalRecord, SessionStore, TurnOpened,
    TurnSettled, TurnSettlementStatus};
use ring::digest::{Context, SHA256};
use serde::Serialize;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

#[path = "support/session_storage.rs"]
mod fixture_storage;

fn receipt<T: Serialize>(records: &[T]) -> Result<String> {
    let mut ctx = Context::new(&SHA256);
    for record in records {
        ctx.update(&serde_json::to_vec(record)?);
        ctx.update(b"\n");
    }
    Ok(ctx.finish().as_ref().iter().map(|b| format!("{b:02x}")).collect())
}

fn summarize(store: &SessionStore, n: usize, rows: usize, records: Vec<JournalRecord>) -> Result<Value> {
    ensure!(n > 0 && records.len() >= n, "journal lost old records");
    let record_hash = receipt(&records[..n])?;
    let record_count = records.len();
    let replay = JournalProjection::build(store.session_id(), records)?;
    ensure!(replay.history.len() >= rows, "canonical history lost old rows");
    ensure!(replay.unsettled_turns.is_empty() && replay.interrupted_model_exchanges.is_empty());
    Ok(json!({
        "session_id": store.session_id(), "session_dir": store.session_dir(),
        "seed_records": n, "seed_records_sha256": record_hash,
        "seed_rows_sha256": receipt(&replay.history[..rows])?,
        "records": record_count, "rows": replay.history.len(), "canonical_validation": "passed",
    }))
}

fn verify(dir: &Path, cwd: &Path, records: usize, rows: usize) -> Result<()> {
    let store = SessionStore::open(fixture_storage::service(cwd, "conversation")?, dir.to_path_buf())?;
    let summary = summarize(&store, records, rows, store.load_records()?)?;
    println!("{summary}");
    Ok(())
}

#[tokio::main]
async fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    ensure!(
        std::env::var_os("PROTEUS_TEST_SESSION_STORAGE_MODULE").is_some(),
        "supply exact native storage binary"
    );
    if args.first().is_some_and(|x| x == "--verify") {
        ensure!(args.len() == 5, "usage: model_prefix_fixture --verify SESSION WORKSPACE RECORDS ROWS");
        return verify(
            &PathBuf::from(&args[1]).canonicalize()?, &PathBuf::from(&args[2]).canonicalize()?,
            args[3].to_str().unwrap_or("").parse()?, args[4].to_str().unwrap_or("").parse()?,
        );
    }
    ensure!(args.len() == 3, "usage: model_prefix_fixture ROOT WORKSPACE PAIRS");
    let root = PathBuf::from(&args[0]).canonicalize()?;
    let cwd = PathBuf::from(&args[1]).canonicalize()?;
    let pairs: usize = args[2].to_str().unwrap_or("").parse()?;
    ensure!((1..=8_000).contains(&pairs), "fixture pairs must be 1..=8,000");
    let session_id = new_session_id();
    let store = SessionStore::new(fixture_storage::service(&cwd, "conversation")?, &root, &cwd, session_id)?;
    let thread = new_thread_id();
    let turn = new_turn_id();
    store.append_execution_journal_entry(
        ExecutionAttribution::for_turn(new_execution_id(), session_id, thread, turn),
        JournalEntry::TurnOpened(TurnOpened {
            task: AgentTask::new("Synthetic preceding turn.", cwd), intent: None,
            base_history_revision: 0, module_epoch: 0, config_snapshot: json!({}),
        }),
    ).await?;
    let mut rows = Vec::with_capacity(2 * pairs + 2);
    rows.push(CanonicalMessage::text(MessageRole::User, "Synthetic preceding turn."));
    for i in 0..pairs {
        let call = format!("seed-read-file-{i:05}");
        rows.push(CanonicalMessage::new(
            MessageRole::Assistant,
            vec![ContentPart::ToolCall { call: ToolCall::new(
                call.clone(), "read_file", json!({"path": format!("synthetic/prior-{i:05}.txt")}),
            ) }],
        ));
        rows.push(CanonicalMessage::new(
            MessageRole::Tool,
            vec![ContentPart::ToolResult { result: ToolResult::ok(call.clone(), "x".repeat(128)) }],
        ).with_tool_call_id(call));
    }
    let last = CanonicalMessage::text(MessageRole::Assistant, "SYNTHETIC_OLD_TAIL_v1");
    let anchor = last.id;
    rows.push(last);
    ensure!(rows.iter().all(|row| !row.parts.is_cold()));
    for chunk in rows.chunks(128) {
        store.append_history(thread, Some(turn), chunk).await?;
    }
    store.append_journal_entry(thread, Some(turn), JournalEntry::TurnSettled(TurnSettled {
        status: TurnSettlementStatus::Success, output: Some(AgentOutput::text("SYNTHETIC_OLD_TAIL_v1")), error: None,
    })).await?;
    let records = store.load_records()?;
    let mut summary = summarize(&store, records.len(), rows.len(), records)?;
    ensure!(summary["rows"] == rows.len() && summary["seed_rows_sha256"] == receipt(&rows)?,
        "canonical round trip differed");
    summary["pairs"] = json!(pairs);
    summary["anchor_id"] = json!(anchor);
    summary["old_tail"] = json!("SYNTHETIC_OLD_TAIL_v1");
    println!("{summary}");
    Ok(())
}
