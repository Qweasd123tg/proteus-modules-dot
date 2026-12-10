
mod w110_oracle {
    use super::*;
    use proteus_contracts::contracts::ModelContextObservation;
    use std::sync::atomic::Ordering::Relaxed;

    fn compact(f: &mut Fixture, changed: bool) {
        let before = f.revision.history_revision;
        let thread_id = f.thread;
        let mut report = HistoryCompactionReport::unchanged(1, None);
        report.changed = true;
        commit(
            f,
            StorageRecordAttribution { execution_id: None, thread_id: Some(thread_id), turn_id: None },
            JournalEntry::HistoryMutated(HistoryMutated {
                previous_revision: before,
                new_revision: before+1,
                mutation: HistoryMutationKind::Replace,
                messages:vec![text("ordinary replacement")],
                compaction:changed.then_some(report),
                tool_results:vec![],
            }),
        );
    }

    #[test]
    fn context_before_turn_uses_prior_facts_without_projecting_later_records() {
        for kind in backends() {
            let mut f=Fixture::new(kind);
            f.append_owned(vec![text("start of session")]);
            for _ in 0..8 {
                add_turn(&mut f,false);
                compact(&mut f,true);
            }
            let before=f.revision.session_seq;
            add_turn(&mut f,false);
            let immediate=f.snapshot();
            let rows=f.service.execute(SessionStorageRequest::ReadRecords{ snapshot:immediate, after_seq:before, limit:1 }).unwrap();
            let SessionStorageResponse::Records{page}=rows else {panic!("record response")};
            assert!(matches!(page.records[0].entry, JournalEntry::TurnOpened(_)));
            let target=page.records[0].turn_id.unwrap();

            // A later reset must not erase the retained before-turn facts.
            compact(&mut f,false);
            for _ in 0..8 {compact(&mut f,true);}
            let selected=f.snapshot();
            add_turn(&mut f,false);
            let superseded=f.snapshot();
            f.service.execute(SessionStorageRequest::ReleaseWriter{lease:f.lease.clone()}).unwrap();

            for (case, snapshot, turn_id) in [
                ("matching",selected.clone(),target),
                ("superseded",superseded.clone(),target),
                ("unknown",superseded,new_turn_id()),
            ] {
                crate::diagnostics::reset();
                crate::snapshot::W110_CONTEXT_APPLIES.store(0,Relaxed);
                let row_count=snapshot.revision.session_seq;
                let outcome=f.service.execute(SessionStorageRequest::ReadModelContextBeforeTurn{snapshot,turn_id});
                let applied=crate::snapshot::W110_CONTEXT_APPLIES.load(Relaxed);
                let decoded=crate::diagnostics::get().decoded;
                assert_eq!(decoded,row_count);
                let wire=if case=="matching" {
                    let out=outcome.unwrap();
                    assert_eq!(out,SessionStorageResponse::ModelContext {
                        observations:(0..8).flat_map(|_| [
                            ModelContextObservation::Usage{total_tokens:150,last_tokens:150},
                            ModelContextObservation::HistoryCompacted,
                        ]).collect(),
                    });
                    serde_json::to_string(&out).unwrap()
                } else {
                    let err=outcome.unwrap_err().to_string();
                    assert_eq!(err,"model context requested outside the latest admitted turn");
                    err
                };
                println!("{kind:?}/{case}: apply={applied} decoded={decoded} before={before} result={}",crate::io::sha256_hex(wire.as_bytes()));
            }
        }
    }
}
