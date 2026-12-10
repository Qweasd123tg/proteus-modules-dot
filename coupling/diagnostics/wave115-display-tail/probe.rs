
#[cfg(test)]
static W115_SLOTS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

#[cfg(test)]
mod w115_oracle {
    use super::*;
    use proteus_contracts::{
        domain::AgentTask,
        storage::journal::{HistoryMutated,TurnOpened},
    };
    use std::{cell::Cell,sync::atomic::Ordering::Relaxed};

    fn fixture(dir: &Path, count: u64, barrier: u64, mixed: bool) -> Vec<Vec<u8>> {
        (1..=count).map(|seq| {
            let mut message = crate::tests::text(&format!("history row {seq}: 🌍"));
            message.id=Uuid::from_u128(1000+seq as u128);
            message.parts[0].part_id=Uuid::from_u128(2000+seq as u128);
            let entry=if mixed && seq%13==0 {
                JournalEntry::TurnOpened(TurnOpened{
                    task:AgentTask::new("side event","/tmp".into()),
                    intent:None,base_history_revision:0,module_epoch:0,config_snapshot:serde_json::json!({}),
                })
            } else {
                JournalEntry::HistoryMutated(HistoryMutated{
                    previous_revision:seq-1,new_revision:seq,
                    mutation:if seq==barrier{HistoryMutationKind::Replace}else{HistoryMutationKind::Append},
                    messages:vec![message],compaction:None,tool_results:vec![],
                })
            };
            let record=JournalRecord {
                schema_version:JOURNAL_SCHEMA_VERSION, record_id:Uuid::from_u128(3000+seq as u128),
                session_seq:seq,timestamp_ms:0,session_id:Uuid::from_u128(1),execution_id:None,
                turn_id:Some(Uuid::from_u128(2)),thread_id:Some(Uuid::from_u128(3)),entry,
            };
            let (mut line,blobs)=codec::encode(dir,&record,usize::MAX).unwrap();
            assert!(blobs.is_empty());
            assert_eq!(line.pop(),Some(b'\n'));
            line
        }).collect()
    }

    #[test]
    fn only_selectable_history_candidates_need_storage() {
        let dir=tempfile::tempdir().unwrap();
        let session=Uuid::from_u128(1);
        for (case,count,barrier,mixed) in [
            ("small",64,0,false),
            ("exact",128,0,false),
            ("large",600,0,false),
            ("checkpoint",600,507,false),
            ("mixed",600,507,true),
        ] {
            let lines=fixture(dir.path(),count,barrier,mixed);
            let window=lines.join(&b'\n');
            assert!(window.len()<=WINDOW_BYTES as usize);
            let calls=Cell::new(0);
            let result=project_tail(dir.path(),session,&window,&||{
                calls.set(calls.get()+1);
                false
            }).unwrap();
            assert!(result.windows(2).all(|w|w[0].session_seq < w[1].session_seq));
            assert!(result.len()<=SESSION_STORAGE_MAX_DISPLAY_TAIL_RECORDS);
            if !mixed {
                let expected=(count.saturating_sub(127).max(1).max(barrier)..=count).collect::<Vec<_>>();
                assert_eq!(result.iter().map(|row|row.session_seq).collect::<Vec<_>>(),expected);
            }
            let slots=W115_SLOTS.load(Relaxed);
            let output=crate::io::sha256_hex(&serde_json::to_vec(&result).unwrap());
            println!("{case}: candidate_slots={slots} candidate_capacity_bytes={} cancel_checks={} result_len={} output={output}",slots*std::mem::size_of::<Candidate>(),calls.get(),result.len());
            if case=="large" {
                let mut damaged=lines.clone();
                let mut old: serde_json::Value=serde_json::from_slice(&damaged[0]).unwrap();
                old["payload"]=serde_json::json!({"storage":"blob"});
                damaged[0]=serde_json::to_vec(&old).unwrap();
                let error=project_tail(dir.path(),session,&damaged.join(&b'\n'),&||false).unwrap_err();
                assert_eq!(error.to_string(),"missing display tail blob size");
                old["session_seq"]=0.into();
                damaged[0]=serde_json::to_vec(&old).unwrap();
                let error=project_tail(dir.path(),session,&damaged.join(&b'\n'),&||false).unwrap_err();
                assert_eq!(error.to_string(),"display tail is not a contiguous journal suffix");
                let tick=Cell::new(0);
                let error=project_tail(dir.path(),session,&window,&||{tick.set(tick.get()+1);tick.get()>610}).unwrap_err();
                assert_eq!(error.to_string(),"display tail read canceled");
                assert_eq!(tick.get(),611);
            }
        }
    }
}
