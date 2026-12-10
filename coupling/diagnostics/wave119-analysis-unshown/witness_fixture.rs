use super::*;
use crate::{
    contracts::ContextBuildOutcome,
    core::{ContextRequestRecorded, ContextResponseRecorded, HistoryMutated, HistoryMutationKind, JOURNAL_SCHEMA_VERSION, TurnOpened},
    domain::{AgentTask, ContextBundle, ContextChunk, new_execution_id, new_record_id, new_session_id, new_thread_id, new_turn_id},
    model_standard::{CanonicalMessage, ContentPart, MessageRole},
};
use serde_json::json;

#[derive(Debug, PartialEq, Eq)]
struct Retained {
    records: usize,
    unshown_text_bytes: usize,
}

fn boundary(records: &[JournalRecord]) -> Retained {
    let unshown_text_bytes = records.iter().map(|record| match &record.entry {
        JournalEntry::ContextRequestRecorded(context) => context.task.text.len(),
        JournalEntry::ContextResponseRecorded(context) => match &context.outcome {
            ContextBuildOutcome::Success { bundle } => bundle.chunks.iter().map(|chunk| chunk.content.len()).sum(),
            _ => 0,
        },
        JournalEntry::HistoryMutated(history) if history.compaction.is_none() => history.messages.iter().flat_map(|message| &message.parts).map(|part| match &part.payload {
            ContentPart::Text { text } => text.len(),
            _ => 0,
        }).sum(),
        _ => 0,
    }).sum();
    Retained { records: records.len(), unshown_text_bytes }
}

#[test]
fn selected_turn_view_reports_identically_after_early_payload_release() {
    let session = new_session_id();
    let turn = new_turn_id();
    let thread = new_thread_id();
    let execution = new_execution_id();
    let mut seq = 0;
    let mut record = |has_execution, entry| {
        seq += 1;
        JournalRecord {
            schema_version: JOURNAL_SCHEMA_VERSION,
            record_id: new_record_id(),
            session_seq: seq,
            timestamp_ms: seq as i64,
            session_id: session,
            execution_id: if has_execution { Some(execution) } else { None },
            thread_id: Some(thread),
            turn_id: Some(turn),
            entry,
        }
    };
    let mut records = vec![record(true, JournalEntry::TurnOpened(TurnOpened {
        task: AgentTask::new("visible prompt", "/tmp/synthetic-fixture".into()),
        intent: None,
        base_history_revision: 0,
        module_epoch: 2,
        config_snapshot: json!({}),
    }))];
    for n in 0..8 {
        let invocation_id = uuid::Uuid::from_u128(n+1);
        records.push(record(true, JournalEntry::ContextRequestRecorded(ContextRequestRecorded {
            invocation_id,
            task: AgentTask::new("hidden context task", "/tmp/synthetic-fixture".into()),
        })));
        records.push(record(true, JournalEntry::ContextResponseRecorded(ContextResponseRecorded {
            invocation_id,
            outcome: ContextBuildOutcome::Success {
                bundle: ContextBundle::new(vec![ContextChunk::new("fixture", "x".repeat(512*1024))]),
            },
        })));
        records.push(record(false, JournalEntry::HistoryMutated(HistoryMutated {
            previous_revision: n as u64,
            new_revision: n as u64 + 1,
            mutation: HistoryMutationKind::Append,
            messages: vec![CanonicalMessage::text(MessageRole::User, "h".repeat(512*1024))],
            compaction: None,
            tool_results: vec![],
        })));
    }
    for requested in [None, Some(turn)] {
        let (before, b) = old_project(session, records.clone(), requested).unwrap();
        let (after, a) = new_project(session, records.clone(), requested).unwrap();
        assert_eq!(serde_json::to_vec(&before).unwrap(), serde_json::to_vec(&after).unwrap());
        assert_eq!(before.revision, records.last().unwrap().session_seq);
        assert_eq!(b, Retained { records:25, unshown_text_bytes: 8*1024*1024 + 8*"hidden context task".len() });
        assert_eq!(a, Retained { records:1, unshown_text_bytes: 0 });
        println!("request={requested:?} before={b:?} after={a:?}");
    }
    let absent = new_turn_id();
    assert_eq!(
        old_project(session, records.clone(), Some(absent)).unwrap_err().to_string(),
        new_project(session, records, Some(absent)).unwrap_err().to_string(),
    );
}
