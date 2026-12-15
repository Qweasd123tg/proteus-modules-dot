#[cfg(test)]
#[test]
fn arch143_files_cache() {
    use std::io::Write;
    let mut out = std::io::BufWriter::new(
        std::fs::File::create(std::env::var_os("FILES_TRACE").unwrap()).unwrap(),
    );
    let host = Host::default(); // No server: a local toggle cannot fall back to HTTP.
    let mut same = 0;
    let mut changed = 0;
    let mut switches = 0;
    let mut swaps = 0;
    for path in ["README.md", "заметка.MARKDOWN", "code.rs", "a b/💡.txt"] {
        for mode in ["file", "source", "diff", "custom/вид", ""] {
            let cases = [
                Value::Null,
                json!(false),
                json!({}),
                json!({"kind":"binary"}),
                json!({"kind":"too_large"}),
                json!({"kind":"unavailable"}),
                json!({"kind":"legacy"}),
                json!({"text":17,"patch":false}),
                json!({"text":"","patch":""}),
                json!({"text":"Двоичный файл","patch":"Изменений нет"}),
                json!({"text":"# A","patch":"+A"}),
                json!({"text":"# A","patch":"+B"}),
                json!({"text":"# B","patch":"+A"}),
                json!({"text":"# A","patch":"+A","new":1}),
                json!({"text":"№1\r\n\t🚀","patch":"+№1\r\n\t🚀"}),
                json!({"kind":"too_large","text":"text only"}),
                json!({"kind":"binary","patch":"patch only"}),
                json!({"kind":"binary","text":null,"patch":null}),
            ];
            for (i, before) in cases.iter().enumerate() {
                for (j, after) in cases.iter().enumerate() {
                    let mut docs = Documents::default();
                    let sibling = docs.store_reply("other.md", mode, before);
                    let a = docs.store_reply(path, mode, before);
                    let old = Arc::downgrade(&a);
                    let old_time = Instant::now() - crate::POLL;
                    docs.0.get_mut(mode).unwrap().get_mut(path).unwrap().checked = old_time;
                    let b = docs.store_reply(path, mode, after);
                    let slot = docs.get(path, mode).unwrap();
                    assert!(slot.checked > old_time);
                    assert!(Arc::ptr_eq(&slot.body, &b));
                    assert!(Arc::ptr_eq(
                        &docs.get("other.md", mode).unwrap().body,
                        &sibling
                    ));
                    assert_eq!(*b, preview_body(after, path, mode));
                    let kept = Arc::ptr_eq(&a, &b);
                    assert_eq!(kept, a == b);
                    if kept {
                        same += 1
                    } else {
                        changed += 1
                    }
                    drop(a);
                    assert_eq!(old.upgrade().is_some(), kept);
                    writeln!(out, "{path:?} {mode:?} {i} {j} {kept} {b}").unwrap();
                    let last = Arc::downgrade(&b);
                    drop(b);
                    docs.release(path);
                    assert!(last.upgrade().is_none());
                    assert!(docs.get("other.md", mode).is_some());
                }
            }
        }
        for first in ["file", "source"] {
            let second = alternate_text_mode(first).unwrap();
            let mut docs = Documents::default();
            let mut text = String::from("# начало\n");
            text.push_str(&"а".repeat(131072));
            let payload = json!({"text":text,"patch":"+keep"});
            let diff = docs.store_reply(path, "diff", &payload);
            let extra = docs.store_reply(path, "custom/вид", &payload);
            let mut current = docs.store_reply(path, first, &payload);
            let repeated = docs.store_reply(path, first, &payload);
            assert!(Arc::ptr_eq(&current, &repeated));
            drop(repeated);
            let initial = Instant::now() - crate::POLL;
            docs.0
                .get_mut(first)
                .unwrap()
                .get_mut(path)
                .unwrap()
                .checked = initial;
            if paths::language(path) == "markdown" {
                for mode in [second, first].into_iter().cycle().take(16) {
                    let old = Arc::downgrade(&current);
                    current = docs.body(&host, path, mode).unwrap();
                    assert!(old.upgrade().is_none());
                    assert_eq!(docs.get(path, mode).unwrap().checked, initial);
                    assert!(docs.get(path, alternate_text_mode(mode).unwrap()).is_none());
                    assert_eq!(*current, preview_body(&payload, path, mode));
                    assert!(Arc::ptr_eq(&docs.get(path, "diff").unwrap().body, &diff));
                    assert!(Arc::ptr_eq(
                        &docs.get(path, "custom/вид").unwrap().body,
                        &extra
                    ));
                    writeln!(
                        out,
                        "local {path} {mode} {} {}",
                        current["type"],
                        text.len()
                    )
                    .unwrap();
                    switches += 1;
                }
            }
            for mode in [second, first].into_iter().cycle().take(16) {
                let old = Arc::downgrade(&current);
                current = docs.store_reply(path, mode, &payload);
                assert!(old.upgrade().is_none());
                assert!(docs.get(path, mode).unwrap().checked > initial);
                assert!(docs.get(path, alternate_text_mode(mode).unwrap()).is_none());
                assert_eq!(*current, preview_body(&payload, path, mode));
                assert!(Arc::ptr_eq(&docs.get(path, "diff").unwrap().body, &diff));
                assert!(Arc::ptr_eq(
                    &docs.get(path, "custom/вид").unwrap().body,
                    &extra
                ));
                writeln!(
                    out,
                    "http-reply {path} {mode} {} {}",
                    current["type"],
                    text.len()
                )
                .unwrap();
                swaps += 1;
            }
        }
    }
    out.flush().unwrap();
    eprintln!(
        "unchanged={same} replaced={changed} local_switches={switches} cross_mode_replies={swaps}"
    );
}
