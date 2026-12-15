use proteus_session_semantics::{
    contracts::ContextBuildOutcome,
    domain::{AgentTask, ExecutionId, ToolResult},
    journal::{
        ContextRequestRecorded, ContextResponseRecorded, HistoryMutated, HistoryMutationKind,
        JOURNAL_SCHEMA_VERSION, JournalEntry, JournalProjection, JournalReadRecord, JournalRecord,
        JournalValidationState, ToolResultRecorded, TurnOpened, TurnSettled, TurnSettlementStatus,
    },
};
use serde_json::Value;
use std::{
    collections::BTreeMap,
    io::{self, Write},
};
use uuid::Uuid;

const SESSION: Uuid = Uuid::from_u128(1);
const TURN: Uuid = Uuid::from_u128(2);
const THREAD: Uuid = Uuid::from_u128(3);
const EXECUTION: ExecutionId = ExecutionId::from_uuid(Uuid::from_u128(4));
const CONTEXT: Uuid = Uuid::from_u128(5);
const TASK_DIR: &str = "/arch153-fixture";

fn task() -> AgentTask {
    AgentTask::new("Work item 測試", TASK_DIR.into())
}

fn entry(kind: u8, alt: bool) -> JournalEntry {
    match kind {
        0 => JournalEntry::TurnOpened(TurnOpened {
            task: task(),
            intent: None,
            base_history_revision: u64::from(alt),
            module_epoch: 0,
            config_snapshot: Value::Null,
        }),
        1 => JournalEntry::TurnSettled(TurnSettled {
            status: TurnSettlementStatus::Success,
            output: None,
            error: None,
        }),
        2 => JournalEntry::ContextRequestRecorded(ContextRequestRecorded {
            invocation_id: CONTEXT,
            task: task(),
        }),
        3 => JournalEntry::ContextResponseRecorded(ContextResponseRecorded {
            invocation_id: CONTEXT,
            outcome: ContextBuildOutcome::Error {
                message: "sample context unavailable".into(),
                causes: vec![],
            },
        }),
        4 => JournalEntry::ToolResultRecorded(ToolResultRecorded {
            result: ToolResult::ok("sample".into(), "local record"),
        }),
        5 => JournalEntry::HistoryMutated(HistoryMutated {
            previous_revision: u64::from(alt),
            new_revision: u64::from(alt) + 1,
            mutation: HistoryMutationKind::Checkpoint,
            messages: vec![],
            compaction: None,
            tool_results: vec![],
        }),
        6 => JournalEntry::HistoryMutated(HistoryMutated {
            previous_revision: u64::from(alt),
            new_revision: u64::from(alt) + 1,
            mutation: HistoryMutationKind::Append,
            messages: vec![],
            compaction: None,
            tool_results: vec![],
        }),
        _ => unreachable!(),
    }
}

fn record_at(seq: u64, kind: u8, mask: u8, alt: bool, mismatch: bool) -> JournalRecord {
    JournalRecord {
        schema_version: JOURNAL_SCHEMA_VERSION,
        record_id: Uuid::from_u128(100 + seq as u128),
        session_seq: seq,
        timestamp_ms: seq as i64,
        session_id: SESSION,
        turn_id: (mask & 1 != 0).then_some(if mismatch { Uuid::from_u128(21) } else { TURN }),
        thread_id: (mask & 2 != 0).then_some(if mismatch {
            Uuid::from_u128(31)
        } else {
            THREAD
        }),
        execution_id: (mask & 4 != 0).then_some(if mismatch {
            ExecutionId::from_uuid(Uuid::from_u128(41))
        } else {
            EXECUTION
        }),
        entry: entry(kind, alt),
    }
}

fn first_issue(
    record: &JournalRecord,
    base: &[JournalRecord],
    kind: u8,
    mask: u8,
) -> Option<String> {
    let rid = record.record_id;
    let k = record.entry.kind();
    let seq = base.len() as u64 + 1;
    if record.schema_version != JOURNAL_SCHEMA_VERSION {
        return Some(format!(
            "unsupported journal schema_version {} in record {rid}; expected {JOURNAL_SCHEMA_VERSION}",
            record.schema_version
        ));
    }
    if record.session_id != SESSION {
        return Some(format!(
            "journal record {rid} belongs to session {}, expected {SESSION}",
            record.session_id
        ));
    }
    if record.session_seq != seq {
        return Some(format!(
            "journal sequence mismatch: expected {seq}, found {}",
            record.session_seq
        ));
    }
    if base.iter().any(|x| x.record_id == rid) {
        return Some(format!("duplicate journal record_id {rid}"));
    }
    if matches!(kind, 1 | 5 | 6) && mask & 4 != 0 {
        return Some(format!(
            "journal record {rid} ({k:?}) is a chat/session lifecycle fact and must not carry execution_id"
        ));
    }
    let field = match kind {
        0 if mask & 1 == 0 => "turn_id",
        0 if mask & 2 == 0 => "thread_id",
        0 | 2..=4 if mask & 4 == 0 => "execution_id",
        1 if mask & 1 == 0 => "turn_id",
        // Checkpoint deliberately not asserted here: revision/scope can fail earlier.
        _ => return None,
    };
    Some(format!("journal record {rid} ({k:?}) requires {field}"))
}

fn main() {
    let one = record_at(1, 0, 7, false, false);
    let two = record_at(2, 1, 3, false, false);
    let child_context = record_at(2, 2, 7, false, false);
    let detached = record_at(1, 2, 4, false, false);
    let baselines = [
        vec![],
        vec![one.clone()],
        vec![one.clone(), two],
        vec![one, child_context],
        vec![detached],
    ];
    let mut report = io::BufWriter::new(io::stdout().lock());
    let mut count = BTreeMap::<&str, usize>::new();
    for (index, baseline) in baselines.iter().enumerate() {
        assert!(JournalProjection::build(SESSION, baseline.clone()).is_ok());
        for kind in 0..=6 {
            for mask in 0..=7 {
                for envelope in 0..=6 {
                    for alt in [false, true] {
                        for mismatch in [false, true] {
                            let seq = baseline.len() as u64 + 1;
                            let mut record = record_at(seq, kind, mask, alt, mismatch);
                            match envelope {
                                1 => record.session_seq += 2,
                                2 => record.session_id = Uuid::from_u128(999),
                                3 => record.schema_version += 1,
                                4 | 5 | 6 => {
                                    if let Some(first) = baseline.first() {
                                        record.record_id = first.record_id;
                                    }
                                }
                                _ => {}
                            }
                            if envelope == 5 {
                                record.session_seq += 2;
                            }
                            if envelope == 6 {
                                record.schema_version += 1;
                                record.session_id = Uuid::from_u128(999);
                                record.session_seq += 2;
                            }
                            let decoded = JournalReadRecord::from(record.clone());
                            let mut rows = baseline.clone();
                            rows.push(record.clone());

                            let projection = JournalProjection::build(SESSION, rows.clone());
                            let expected = projection.as_ref().err().map(ToString::to_string);
                            let strict = JournalValidationState::validate_records(SESSION, &rows);
                            assert_eq!(strict.as_ref().err().map(ToString::to_string), expected);
                            if let Some(independent) = first_issue(&record, baseline, kind, mask) {
                                assert_eq!(expected.as_deref(), Some(independent.as_str()));
                            }
                            let mut borrowed = JournalValidationState::default();
                            let mut next = 1;
                            for prev in baseline {
                                borrowed.apply_sequenced(SESSION, prev, &mut next).unwrap();
                            }
                            assert_eq!(seq, next);
                            let mut known = borrowed.clone();
                            let mut owned = borrowed.clone();
                            let mut clone_seq = next;
                            let mut owned_seq = next;
                            let value = borrowed.apply_sequenced(SESSION, &record, &mut next);
                            let read = known.apply_decoded_ref(SESSION, &decoded, &mut clone_seq);
                            let mut observed = Vec::new();
                            let folded = owned.apply_decoded_for_read(
                                SESSION,
                                decoded,
                                &mut owned_seq,
                                |r| observed.push(r.clone()),
                            );
                            for o in [&value, &read, &folded] {
                                assert_eq!(o.as_ref().err().map(ToString::to_string), expected);
                            }
                            let success = expected.is_none();
                            assert_eq!(next, seq + u64::from(success));
                            assert_eq!(clone_seq, next);
                            assert_eq!(owned_seq, next);
                            assert_eq!(observed, if success { vec![record] } else { vec![] });
                            let category = if let Some(expected) = &expected {
                                if expected.ends_with("requires turn_id") {
                                    "turn"
                                } else if expected.ends_with("requires thread_id") {
                                    "thread"
                                } else if expected.ends_with("requires execution_id") {
                                    "execution"
                                } else {
                                    "other errors"
                                }
                            } else {
                                "success"
                            };
                            *count.entry(category).or_default() += 1;

                            if let Ok(artifact) = projection {
                                assert_eq!(artifact.records, rows);
                                assert_eq!(artifact.history, borrowed.history());
                                assert_eq!(artifact.history, known.history());
                                assert_eq!(artifact.history, owned.history());
                                assert_eq!(artifact.history_revision, borrowed.history_revision());
                                assert_eq!(artifact.history_revision, known.history_revision());
                                assert_eq!(artifact.history_revision, owned.history_revision());
                                writeln!(report, "{index}/{kind}/{mask}/{envelope}/{alt}/{mismatch}/ok: {} {} {} {} {}",
                                    artifact.history_revision, artifact.records.len(),
                                    artifact.unsettled_turns.len(), artifact.unresolved_tool_calls.len(),
                                    artifact.interrupted_context_builds.len()).unwrap();
                            } else {
                                writeln!(
                                    report,
                                    "{index}/{kind}/{mask}/{envelope}/{alt}/{mismatch}/{}",
                                    expected.unwrap()
                                )
                                .unwrap();
                            }
                        }
                    }
                }
            }
        }
    }
    report.flush().unwrap();
    for k in ["success", "turn", "thread", "execution", "other errors"] {
        assert!(count[k] > 0);
    }
    eprintln!("cases {} {count:?}", count.values().sum::<usize>());
}
