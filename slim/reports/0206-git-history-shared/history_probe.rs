/* Temporary isolated tests. Use the real /workspace/log projection without
selecting a server or reading files. Emit each complete view to stderr
so both revisions can be compared byte-for-byte without persisting it. */
#[cfg(test)]
mod arch51 {
    use super::*;

    fn wire(log: &Log) -> Vec<u8> {
        serde_json::to_vec(&(
            format!("{log:?}"),
            log.can_page_branch(),
            rows(&log.entries, Some("aBλ")),
            panel_rows(&log.entries, 7200.0),
        ))
        .unwrap()
    }

    fn project(host: &mut Host, raw: Value, graph: bool, skip: usize) -> Log {
        let (limit, offset) = (PAGE.to_string(), skip.to_string());
        let scope = if graph { "true" } else { "false" };
        let q = [
            ("limit", limit.as_str()),
            ("skip", offset.as_str()),
            ("all", scope),
        ];
        host.arch51_seed(&q, raw.clone());
        let result = Git::fetch_log(host, graph, skip).unwrap();
        let cached = host.deferred_shared_api("/workspace/log", &q).unwrap();
        assert_eq!(Arc::strong_count(&cached), 2);
        assert_eq!(*cached, raw);
        let weak = Arc::downgrade(&cached);
        drop(cached);
        host.invalidate_http_reads();
        assert!(weak.upgrade().is_none());
        #[cfg(not(arch51candidate))]
        let from_single = Log::decode_page(Arc::new(raw), graph);
        #[cfg(arch51candidate)]
        let from_single = Log::decode_page(&raw, graph);
        let bytes = wire(&result);
        assert_eq!(bytes, wire(&from_single));
        eprintln!("CASE {}", std::str::from_utf8(&bytes).unwrap());
        result
    }

    #[test]
    fn from_real_cached_arc_and_private_single_input() {
        let mut host = Host::default();
        host.session = Some("fixture-51".into());
        host.workspace = Some("workspace-51".into());
        let heads = [
            Value::Null,
            json!(false),
            json!("a".repeat(39)),
            json!("a".repeat(40)),
            json!("B".repeat(64)),
            json!("g".repeat(40)),
            json!("a".repeat(65)),
        ];
        let parents = [
            Value::Null,
            json!({}),
            json!([]),
            json!([null]),
            json!(["A"]),
            json!(["A", null, "", false, "A", "λ"]),
        ];
        let refs = [
            Value::Null,
            json!({}),
            json!([]),
            json!([
                {"name":"trunk","kind":"head"}, {"kind":"tag","name":"b"},
                {"kind":"branch","name":"β"}, null, {"kind":"tag","name":"a"},
                {"kind":"other","name":false}
            ]),
        ];
        let shorts = [
            Value::Null,
            json!(false),
            json!(""),
            json!("aB"),
            json!("aBλ"),
            json!("alias-λ"),
        ];
        let mut count = 0;
        for graph in [false, true] {
            for raw in [
                json!(false),
                Value::Null,
                json!({}),
                json!({"entries":false,"has_more":5}),
                json!({"entries":[],"has_more":false}),
                json!({"entries":[null,false,""]}),
            ] {
                assert!(!project(&mut host, raw, graph, 0).can_page_branch());
                count += 1;
            }
            for head in &heads {
                for parent in &parents {
                    for chips in &refs {
                        for short in &shorts {
                            let raw = json!({
                                "head":head, "has_more":true, "unused":"dropped",
                                "entries":[{"hash":"aBλ","short":short,"author":"A",
                                   "summary":"λ / \n \t 🚀","email":"123+demo[bot]@users.noreply.github.com",
                                   "parents":parent, "refs":chips, "time":3.5},
                                   {"hash":42,"short":[],"summary":true,"email":null,
                                   "author":{}, "parents":{}, "refs":false, "time":"invalid"}]
                            });
                            let log = project(&mut host, raw, graph, 100);
                            assert_eq!(log.entries.len(), 2);
                            assert_eq!(
                                log.can_page_branch(),
                                head == &heads[3] || head == &heads[4]
                            );
                            assert!(log.more);
                            let first = &log.entries[0];
                            assert_eq!(first.hash(), "aBλ");
                            assert_eq!(first.short(), short.as_str().unwrap_or(""));
                            assert_eq!(first.github_user_id.unwrap().get(), 123);
                            assert_eq!(first.email.is_empty(), !graph);
                            assert_eq!(
                                first.parents.has_any(),
                                parent.as_array().is_some_and(|v| !v.is_empty())
                            );
                            assert_eq!(
                                first.refs.len(),
                                if chips == &refs[3] {
                                    if graph { 6 } else { 2 }
                                } else {
                                    0
                                }
                            );
                            assert_eq!(first.time, Some(3.5));
                            assert!(log.entries[1].time.is_none());
                            count += 1;
                        }
                    }
                }
            }
        }
        assert_eq!(count, 2028);
    }

    #[test]
    fn cached_two_page_head_continuity_and_graph() {
        for graph in [false, true] {
            for end in [json!("a".repeat(40)), json!("b".repeat(40)), Value::Null] {
                let mut host = Host::default();
                let mut git = Git::default();
                let scope = if graph { "true" } else { "false" };
                let raw = json!({"head":"a".repeat(40),"has_more":true,
                    "entries":[{"hash":"a","short":"a","parents":["b"]}]});
                host.arch51_seed(&[("limit", "100"), ("skip", "0"), ("all", scope)], raw);
                git.ensure_history(&host, graph).unwrap();
                let tail = json!({"head":end,"has_more":false,
                    "entries":[{"hash":"b","short":"b","parents":[]}]});
                host.arch51_seed(&[("limit", "100"), ("skip", "1"), ("all", scope)], tail);
                git.more(&host, graph).unwrap();
                host.invalidate_http_reads();
                let slot = if graph { &git.graph } else { &git.log };
                if !graph && end == json!("b".repeat(40)) {
                    assert!(slot.is_none());
                    eprintln!("CASE null");
                } else {
                    let log = slot.as_ref().unwrap();
                    assert!(!log.can_page_branch());
                    assert_eq!(
                        log.entries.len(),
                        if !graph && end.is_null() { 1 } else { 2 }
                    );
                    eprintln!("CASE {}", std::str::from_utf8(&wire(log)).unwrap());
                }
            }
        }
    }
}
