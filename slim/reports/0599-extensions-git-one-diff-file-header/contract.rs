
#[cfg(test)]
#[test]
fn arch134_contract() {
    use crate::model::Document;
    let host = Host::default();
    let mut n = 0;
    let mut emit = |row: Value| {
        println!("AB {row}");
        n += 1;
    };
    for path in ["", "dir/a.rs", "путь 🦀\n\"\\\t", "\0\u{000b}✓"] {
        for status in [json!("modified"), json!("renamed"), Value::Null] {
            let entry = json!({"path":path,"status":status,"revision":"r1"});
            let loaded_path = format!("from-diff:{path}");
            let files = [json!({"path":"first"}), entry.clone()];
            let prefix = WorkingDiff::shared(json!({"path":"first","patch":"-old"}));
            let make = |remaining| Page {
                parts: vec![Part {diff: prefix.clone(), remaining}],
                ..Default::default()
            };
            let loading = json!({"path":path,"status":entry.str("status"),"message":"Загрузка…"});
            let size = 32 + loading.to_string().len();
            for budget in [0,31,32,33,size-1,size,size+1,BYTES] {
                let mut page = make(budget);
                let ready = page.load(&files, |_,_| Err(HttpPending.into()));
                assert!(!ready);
                let doc = page.content(&files, false);
                assert_eq!(doc.list("files").len(), 1 + usize::from(budget >= size));
                if budget >= size { assert_eq!(doc["files"][1], loading); }
                emit(json!(["wait", budget, doc]));
            }
            for (kind, message) in [
                ("text", None), ("binary", Some("Двоичный файл")),
                ("too_large",Some("Diff превышает предел 512 КБ")),
                ("unavailable",Some("Diff недоступен")), ("unknown",None),
            ] {
                for patch in [Value::Null, json!(""),json!("+abc\n-\u{0001}\"\\🪐")] {
                    let data = json!({"kind":kind,"path":loaded_path,"revision":"r1","patch":patch});
                    let header = json!({"path":loaded_path,"status":entry.str("status"),"message":message});
                    let diff = WorkingDiff::shared(data.clone());
                    let bytes = 32 + header.to_string().len() + json!(data.str("patch")).to_string().len();
                    for budget in [0,31,32,33,bytes-1,bytes,bytes+1,BYTES] {
                        let mut page = make(budget);
                        assert!(page.load(&files, |p,r| {
                            assert_eq!(p,path); assert_eq!(r,Some("r1")); Ok(diff.clone())
                        }));
                        let doc = page.content(&files, true);
                        assert_eq!(page.limited,budget<bytes);
                        assert_eq!(page.remaining(),budget.checked_sub(bytes).unwrap_or(budget));
                        if budget >= bytes {assert_eq!(doc["files"][1],header);}
                        emit(json!(["ready",budget,doc,page.remaining(),page.limited,page.next]));
                    }
                    let mut page = make(bytes);
                    assert!(!page.load(&files, |_,_| Err(HttpPending.into())));
                    assert!(page.load(&files, |_,_| Ok(diff.clone())));
                    assert_eq!(page.remaining(),0);
                    let mut updated = files.clone();
                    updated[0]["revision"] = json!("first");
                    page.revalidate(&updated);
                    assert_eq!(page.parts.len(),0);
                    assert_eq!(page.remaining(),BYTES);
                    emit(json!(["revalidated",page.content(&updated,false)]));
                    for present in [false,true] {
                        let mut git = Git::default();
                        if present {
                            git.changes=Arc::new(json!({"entries":[entry]}));
                        }
                        git.diffs.insert(path.to_owned(),diff.clone());
                        let single = git.document(&host,"one",&Document::Diff(path)).unwrap();
                        let text = single.to_string();
                        assert!(text.contains("from-diff:"));
                        emit(json!(["worktree",present,single]));
                    }
                }
            }
            for truncated in [false,true] {
                for partial in [false,true] {
                    let hash = "b".repeat(40);
                    let mut git=Git::default();
                    let commit = json!({"hash":hash,"short":"bbbbbbb","patch":"-1\n","files":[entry,{"path":"text","added":0,"status":"deleted"},{"path":"empty","added":null},null],"truncated":truncated,"files_truncated":partial});
                    git.history_cache.insert_commit(&hash,commit);
                    let all = git.document(&host,"all",&Document::Commit(&hash)).unwrap();
                    assert!(all.to_string().contains(if truncated {"Выберите файл"} else {"Двоичный файл"}));
                    emit(json!(["commit",truncated,partial,all]));
                    for name in [path,"file-not-in-list"] {
                        git.commit_files.insert(hash.clone(), name.to_owned());
                        git.history_cache.insert_diff(&hash,name,json!({"path":loaded_path,"kind":"unavailable","patch":"+++"}));
                        let picked=git.document(&host,"picked",&Document::Commit(&hash)).unwrap();
                        assert!(picked.to_string().contains("Diff недоступен"));
                        emit(json!(["picked", truncated,partial,picked]));
                    }
                }
            }
        }
    }
    assert_eq!(n, 4 * 3 * (8 + 5 * 3 * (8 + 1 + 2) + 4 * 3));
}
