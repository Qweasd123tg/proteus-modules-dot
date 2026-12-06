//! Link the exact private Core receipt helper to the actual Modules carrier.
//! Synthetic admission and base seal only; no AgentRuntime or live routes.
use anyhow::{Context, Result, ensure};
use proteus_contracts::{
    contracts::{ExecutionAttribution, StorageRevision},
    domain::{AgentOutput, ExecutionId},
    model_standard::{CanonicalMessage, MessageRole},
};
use record_store::sqlite_conversation::{
    Boundary, ConversationBinding, SqliteConversationWriter, TurnAppend, TurnReceipt,
    read_conversation_turn,
};
use serde_json::{Value, json};
use std::path::Path;
use uuid::Uuid;

mod turn_terminal;
use turn_terminal::{EncodedTurnTerminal, TurnTerminalBinding, TurnTerminalHistory, recover};

const SESSION: Uuid = Uuid::from_u128(0xa001);
const APPENDED: &str = "typed final result, not what was displayed";
const ALREADY_VISIBLE: &str = "typed result despite no new history";
const TRANSCRIPT: &str = "different stored transcript line";
const SECRET: &str = "synthetic-secret-not-durable";
const BASE_REV: u64 = 4;
const FIRST: StorageRevision = StorageRevision {
    session_seq: 0,
    history_revision: BASE_REV,
};
const SECOND: StorageRevision = StorageRevision {
    session_seq: 1,
    history_revision: BASE_REV + 1,
};

fn slot() -> ConversationBinding {
    ConversationBinding {
        scope: Uuid::from_u128(0xa002),
        log_id: Uuid::from_u128(0xa003),
        session_id: SESSION,
        generation: Uuid::from_u128(0xa004),
        base_history_revision: BASE_REV,
        base_seal_sha256: "d716f3a89201dc74e57b5868d7a5e4ea0732bd0bf59468570e996179a9d2652b".into(),
    }
}

fn turn(n: u128) -> TurnTerminalBinding {
    TurnTerminalBinding {
        operation_id: Uuid::from_u128(0xb000 + n),
        opened_record_id: Uuid::from_u128(0xc000 + n),
        attribution: ExecutionAttribution::for_turn(
            ExecutionId::from_uuid(Uuid::from_u128(0xd000 + n)),
            SESSION,
            Uuid::from_u128(0xa005),
            Uuid::from_u128(0xe000 + n),
        ),
    }
}

fn transcript() -> CanonicalMessage {
    let mut message = CanonicalMessage::text(MessageRole::Assistant, TRANSCRIPT);
    message.id = Uuid::from_u128(0xa006);
    message.parts[0].part_id = Uuid::from_u128(0xa007);
    message.with_metadata(json!({ "secret": SECRET }))
}

fn output(text: &str) -> AgentOutput {
    AgentOutput::new(text, json!({"category":"synthetic","secret":SECRET}))
}

fn revision(boundary: Boundary) -> StorageRevision {
    StorageRevision {
        session_seq: boundary.sequence,
        history_revision: boundary.history_revision,
    }
}

fn append(
    writer: &mut SqliteConversationWriter,
    binding: TurnTerminalBinding,
    expected: StorageRevision,
    history_revision: u64,
    encoded: &EncodedTurnTerminal,
) -> Result<TurnReceipt> {
    writer.commit(TurnAppend {
        operation_id: binding.operation_id,
        expected: Boundary {
            sequence: expected.session_seq,
            history_revision: expected.history_revision,
        },
        history_revision,
        body: encoded.payload(),
    })
}

fn receipt(receipt: &TurnReceipt) -> Value {
    json!({
        "id": receipt.operation_id,
        "previous": revision(receipt.previous),
        "current": revision(receipt.current),
        "row_sha256": receipt.record_sha256,
    })
}

fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    ensure!(
        a.len() == 3 && a[2] == "/fixture",
        "only the isolated synthetic fixture is allowed"
    );
    let root = Path::new(&a[2]);
    let physical = slot();
    let first = turn(1);
    let second = turn(2);
    let first_payload = EncodedTurnTerminal::prepare(
        first,
        FIRST,
        TurnTerminalHistory::Append {
            messages: vec![transcript()],
        },
        output(APPENDED),
    )?;
    let second_payload = EncodedTurnTerminal::prepare(
        second,
        SECOND,
        TurnTerminalHistory::NoChange,
        output(ALREADY_VISIBLE),
    )?;

    match a[1].as_str() {
        "seed" => {
            let mut writer = SqliteConversationWriter::create(root, &physical)?;
            // Intentionally discard the first returned ACK. Cold recovery must
            // use the durable bytes, not a receipt saved in this process.
            let _ = append(&mut writer, first, FIRST, BASE_REV + 1, &first_payload)?;
            let _ = append(&mut writer, second, SECOND, BASE_REV + 1, &second_payload)?;
            drop(writer);
        }
        "cold" => {
            let (physical_first, first_bytes) =
                read_conversation_turn(root, &physical, first.operation_id)?
                    .context("first physical receipt missing after close")?;
            let (physical_second, second_bytes) =
                read_conversation_turn(root, &physical, second.operation_id)?
                    .context("second physical receipt missing after close")?;
            ensure!(
                first_bytes == first_payload.payload() && second_bytes == second_payload.payload(),
                "reopened payload differs from the deterministic typed candidate"
            );
            let one = recover(
                first,
                FIRST,
                physical_first.operation_id,
                physical_first.current.sequence,
                &first_bytes,
            )?;
            let two = recover(
                second,
                SECOND,
                physical_second.operation_id,
                physical_second.current.sequence,
                &second_bytes,
            )?;
            ensure!(
                one == first_payload.confirm(first.operation_id, 1, &first_bytes)?
                    && two == second_payload.confirm(second.operation_id, 2, &second_bytes)?,
                "cold and exact-attempt confirmation disagree"
            );
            ensure!(
                one.revision == SECOND
                    && one.revision == revision(physical_first.current)
                    && two.revision == revision(physical_second.current)
                    && two.revision.session_seq == 2
                    && two.revision.history_revision == BASE_REV + 1,
                "physical and domain receipt revisions disagree"
            );
            ensure!(
                one.output.text == APPENDED
                    && one.output.metadata["secret"] == "[REDACTED]"
                    && two.output.text == ALREADY_VISIBLE
                    && two.output.metadata["secret"] == "[REDACTED]",
                "lost typed durable output or redaction"
            );
            let TurnTerminalHistory::Append { messages } = one.history else {
                anyhow::bail!("first receipt lost the committed append");
            };
            ensure!(
                messages.len() == 1
                    && messages[0].display_text() == TRANSCRIPT
                    && messages[0].metadata["secret"] == "[REDACTED]"
                    && two.history == TurnTerminalHistory::NoChange,
                "stored history lost append/no-change distinction"
            );
            ensure!(
                !std::str::from_utf8(&first_bytes)?.contains(SECRET)
                    && !std::str::from_utf8(&second_bytes)?.contains(SECRET),
                "unredacted data in durable bytes"
            );

            let foreign = TurnTerminalBinding {
                opened_record_id: Uuid::from_u128(0xaaaa),
                ..first
            };
            ensure!(
                recover(foreign, FIRST, first.operation_id, 1, &first_bytes).is_err(),
                "cold accepted a different admission binding"
            );
            let changed = EncodedTurnTerminal::prepare(
                first,
                FIRST,
                TurnTerminalHistory::Append {
                    messages: vec![transcript()],
                },
                output("different typed outcome, identical history"),
            )?;
            ensure!(
                first_payload
                    .confirm(first.operation_id, 1, changed.payload())
                    .is_err(),
                "domain accepted a changed exact attempt"
            );
            ensure!(
                read_conversation_turn(root, &physical, Uuid::from_u128(0xcccc))?.is_none(),
                "cold status invented another row"
            );
            let mut writer = SqliteConversationWriter::open(root, &physical)?;
            ensure!(
                append(&mut writer, first, FIRST, BASE_REV + 1, &first_payload)? == physical_first,
                "retry returned current head instead of the original first receipt"
            );
            ensure!(
                append(&mut writer, second, SECOND, BASE_REV + 1, &second_payload)?
                    == physical_second,
                "retry did not return original NoChange receipt"
            );
            let error = append(&mut writer, first, FIRST, BASE_REV + 1, &changed)
                .expect_err("carrier must reject changed body for the same id");
            ensure!(
                error
                    .to_string()
                    .contains("conflicting Conversation operation retry"),
                "unexpected mismatch error: {error:#}"
            );
            drop(writer);
            println!(
                "{}",
                json!({
                    "append": receipt(&physical_first),
                    "no_change": receipt(&physical_second),
                    "typed_append_sha256": one.body_sha256,
                    "typed_no_change_sha256": two.body_sha256,
                    "cold_matches_both_opaque_bodies": true,
                    "typed_result_differs_from_history": true,
                    "redaction_survived_recovery": true,
                    "changed_output_and_foreign_open_rejected": true,
                    "physical_retry_keeps_historical_receipts": true,
                    "ordinary_chat_or_activation_exercised": false
                })
            );
        }
        _ => anyhow::bail!("unsupported fixture mode"),
    }
    Ok(())
}
