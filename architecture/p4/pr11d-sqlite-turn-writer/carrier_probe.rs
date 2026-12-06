//! Native cross-process fixture for the real SqliteConversationWriter.
//! No application runtime, model, hook, legacy writer, or production launch.
use anyhow::{Context, Result, ensure};
use record_store::sqlite_conversation::{
    Boundary, ConversationBinding, SqliteConversationWriter, TurnAppend, TurnReceipt,
    read_conversation_status,
};
use serde_json::{Value, json};
use std::{
    io::{self, Read, Write},
    path::Path,
};
use uuid::Uuid;

fn receipt(r: TurnReceipt) -> Value {
    json!({
        "operation_id":r.operation_id, "generation":r.generation,
        "previous":{"sequence":r.previous.sequence,"history_revision":r.previous.history_revision},
        "current":{"sequence":r.current.sequence,"history_revision":r.current.history_revision},
        "record_sha256":r.record_sha256,
    })
}

fn emit(value: Value) -> Result<()> {
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, &value)?;
    out.write_all(b"\n")?;
    out.flush()?;
    Ok(())
}

fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().skip(1).collect();
    let [verb, root, scope, log_id, session_id, generation, base_revision, base_seal, more @ ..] =
        a.as_slice()
    else {
        anyhow::bail!("usage: init|hold|commit|status /fixture SCOPE LOG SESSION GENERATION BASE_REV BASE_SEAL [ARG...]");
    };
    // The Python caller mounts only a newly generated scratch root here.
    ensure!(root == "/fixture", "only a dedicated synthetic fixture root is allowed");
    let root = Path::new(root);
    let binding = ConversationBinding {
        scope: Uuid::parse_str(scope)?,
        log_id: Uuid::parse_str(log_id)?,
        session_id: Uuid::parse_str(session_id)?,
        generation: Uuid::parse_str(generation)?,
        base_history_revision: base_revision.parse()?,
        base_seal_sha256: base_seal.to_owned(),
    };
    match (verb.as_str(), more) {
        ("init", []) => {
            let writer = SqliteConversationWriter::create(root, &binding)?;
            drop(writer);
            emit(json!({"state":"created"}))?;
        }
        ("hold", []) => {
            let writer = SqliteConversationWriter::open(root, &binding)?;
            emit(json!({"state":"holding_writer"}))?;
            // A separate process runs competing commits while we block.
            // Closing stdin releases this actual writer, not a stub lock.
            let mut byte = Vec::new();
            io::stdin().take(1).read_to_end(&mut byte)?;
            drop(writer);
            emit(json!({"state":"released_writer"}))?;
        }
        ("commit", [op, old_sequence, old_revision, new_revision, body]) => {
            let mut writer = SqliteConversationWriter::open(root, &binding)?;
            let request = TurnAppend {
                operation_id: Uuid::parse_str(op)?,
                expected: Boundary {
                    sequence: old_sequence.parse()?,
                    history_revision: old_revision.parse()?,
                },
                history_revision: new_revision.parse()?,
                body: body.as_bytes(),
            };
            let result = writer.commit(request).context("durable turn append")?;
            drop(writer);
            emit(receipt(result))?;
        }
        ("status", [op]) => {
            let status = read_conversation_status(root, &binding, Uuid::parse_str(op)?)?;
            emit(match status {
                Some(value) => json!({"state":"committed","receipt":receipt(value)}),
                None => json!({"state":"verified_absent"}),
            })?;
        }
        _ => anyhow::bail!("unsupported test mode or argument count"),
    }
    Ok(())
}
