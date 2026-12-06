//! Passive reconstruction from output of the independently verified stage extractor.
//! No legacy journal, session storage, runtime tools, model, or producer are opened.
mod passive_history;
use anyhow::{Context, Result, ensure};
use proteus_contracts::domain::SessionId;
use proteus_session_semantics::history_message_sha256;
use ring::digest::{Context as DigestContext, SHA256};
use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{self, Read};

const LIMIT: u64 = 17 << 20;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Extracted {
    manifest: Manifest,
    rows: Vec<passive_history::OrderedHistoryRow>,
}
#[derive(Deserialize)]
struct Manifest {
    session_id: SessionId,
    source_last_seq: u64,
    source_history_revision: u64,
    ordered_history_sha256: String,
    history_messages: usize,
    row_count: usize,
    complete_session: bool,
}
fn main() -> Result<()> {
    ensure!(
        std::env::args_os().len() == 1,
        "expected sealed stage extraction on stdin"
    );
    let mut data = Vec::new();
    io::stdin().take(LIMIT + 1).read_to_end(&mut data)?;
    ensure!(data.len() as u64 <= LIMIT, "fixture byte budget");
    let Extracted { manifest: m, rows } =
        serde_json::from_slice::<Extracted>(&data).context("read stage extraction")?;
    ensure!(
        !m.complete_session && m.row_count == rows.len(),
        "wrong probe scope or source count"
    );
    let mut fold = passive_history::PassiveHistory::new(m.session_id);
    for row in rows {
        fold.push(row)?;
    }
    let history = fold.finish(m.source_last_seq, m.source_history_revision)?;
    let mut hasher = DigestContext::new(&SHA256);
    for message in &history {
        hasher.update(&history_message_sha256(message)?);
    }
    let actual = hasher
        .finish()
        .as_ref()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect::<String>();
    ensure!(
        actual == m.ordered_history_sha256 && history.len() == m.history_messages,
        "reconstructed history differs from independent source witness"
    );
    let report: Value = json!({
        "history_revision":m.source_history_revision,"history_sha256":actual,
        "history":history,"complete_session":false,
    });
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
