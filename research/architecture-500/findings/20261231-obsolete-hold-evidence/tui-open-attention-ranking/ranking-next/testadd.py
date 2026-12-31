from pathlib import Path
d=Path('<PHASE_ROOT>/tui-open-ranking-next')
p=d/'open.sparse';s=p.read_text()
test="""    #[test]
    fn reply_duplicate_tracking_matches_the_previous_whole_catalog_set() {
        use opencode_api::{client::Client, memory::Memory};
        use opencode_store::{Data, Options};
        use std::sync::Arc;

        let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
        let data = Data::new(
            Client::with_transport("http://localhost:4096", Arc::new(Memory::new(Vec::new()))).unwrap(),
            Options { directory: "/work".into(), ..Default::default() },
            runtime.handle().clone(),
            || Ok(()),
        );
        for count in [0, 8, 50, 256] {
            for i in 0..count {
                data.remember(fixture_session(i, (i % 7) as f64, i % 11 == 2, i % 13 == 3));
            }
            let recent: Vec<_> = (0..80)
                .map(|i| fixture_session(i / 2 + count / 2, (i % 9) as f64, i % 5 == 0, i % 7 == 0))
                .collect();
            let matched = fixture_session(3, f64::NAN, true, true);
            data.read(|store| {
                for matched in [None, Some(&matched), recent.get(5), recent.get(12)] {
                    // Compare references, not just IDs. An archived/child cached row
                    // may lose to an eligible reply; an exact match admits either.
                    let mut seen = HashSet::new();
                    let old: Vec<_> = store.loaded_sessions().chain(recent.iter()).chain(matched).filter(|session| {
                        let exact = Some(&session.id) == matched.map(|matched| &matched.id);
                        (exact || (session.parent_id.is_none() && session.time.archived.is_none()))
                            && seen.insert(&session.id)
                    }).collect();
                    let new: Vec<_> = open_session_rows(store, &recent, matched).collect();
                    assert_eq!(old.len(), new.len());
                    assert!(old.iter().zip(new).all(|(old, new)| std::ptr::eq(*old, new)));
                }
            });
        }
    }

"""
s=s.replace('    #[test]\n    fn ranking_needs_no_initial_sort_of_loaded_sessions()',test+'    #[test]\n    fn ranking_needs_no_initial_sort_of_loaded_sessions()',1)
(d/'open.final').write_text(s)
