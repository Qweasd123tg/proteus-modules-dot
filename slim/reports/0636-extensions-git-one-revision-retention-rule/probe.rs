
// Standalone differential: append to packages/git/src/cache.rs in throwaway copies only.
#[cfg(test)]
#[test]
fn archived_revision_oracle() {
    use std::io::{BufWriter, Write};
    use proteus_extension::json;
    let mut out = BufWriter::new(std::fs::File::create(std::env::var("TRACE").unwrap()).unwrap());
    let names = ["", "a", "а", "A", "a\t☃", "x/y", "é", "e\u{301}", ":", "λ", "💡", "k", "k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8", "k9", "k10", "k11", "k12", "k13", "k14", "k15", "k16", "k17", "k18", "k19", "k20", "k21", "k22"];
    let tokens = [json!(""), json!("v1"), json!("v2"), json!("β"), json!("A"), json!("a"), json!("\n"), json!(null), json!(5), json!([]), json!({})];
    let mut counter = 0;
    let mut row_scans = 0;
    for n in [0_usize,1,2,3,7,15,16,17,19,33,64] {
        for seed in 0..380 {
            let lim = [16, 16, 1, 2, 0, 3, 16, 16, 26, 32][seed % 10];
            let bytes = [0, 82, BYTES, 301, 1024, BYTES, 155, 1800, BYTES][seed % 9];
            let mut cache = WorkingCache {retention:Retention::with_limits(lim, bytes),..Default::default()};
            let mut immutable = HistoryCache::with_limits(2, BYTES);
            let saved = immutable.insert_commit("a", json!({"hash":"abcdef","short":"a","patch":"immutable"}));
            cache.read_from("left"); cache.read_from("right");
            let mut rows = vec![Value::Null, json!({"path":"wrong"}), json!({"revision":"v2"}),json!({"path": 8, "revision":""})];
            for i in 0..n {
                let k = names[(i+seed) % names.len()];
                let rev = &tokens[(i+seed*5) % tokens.len()];
                let mut data = json!({"path":"reply-can-differ","revision":rev,"patch": format!("+🚀:{}\n{:?}", i, k)});
                if (i + seed)% 19 == 0 { data.as_object_mut().unwrap().remove("revision"); }
                cache.insert(k.to_owned(), WorkingDiff::shared(data));
                rows.push(json!({"path": k,"revision":"never"}));
                if (seed + i) % 4 != 1 {rows.push(json!({"path": k,"revision":rev}));}
                if (i+seed) % 3 != 1 { rows.push(json!({"path":k,"revision":null}));}
                if i%5==0 {let _ = cache.get(names[seed % names.len()]);}
            }
            if seed%2==0 {rows.reverse();}
            if seed%3==0 {rows.truncate(rows.len()/2);}
            if seed%17==0 {rows.clear();}
            if seed%7==0 {rows.extend([json!({"path":"a", "revision":"\n"}),json!({"path":"a","revision":"v1"})]);}
            if seed==352 {rows.splice(0..0, std::iter::repeat_n(json!({"path":"absent","revision":"r"}),4096));}
            for round in 0..3 {
                let before = cache.retention.entries.iter().map(|w| (w.entry.path.clone(), Rc::clone(&w.entry.diff), w.bytes)).collect::<Vec<_>>();
                let retain = |path:&str, diff:&WorkingDiff| diff.data().get("revision").and_then(Value::as_str).and_then(|revision| {
                    rows.iter().position(|r|r.get("path").and_then(Value::as_str).unwrap_or("")==path && r.get("revision").and_then(Value::as_str)==Some(revision))
                });
                let expected = before.iter().filter(|(p,d,_)| retain(p,d).is_some()).collect::<Vec<_>>();
                let expected_visits = before.iter().filter(|(_,d,_)|d.data().get("revision").is_some_and(Value::is_string))
                    .map(|(p,d,_)|retain(p,d).map_or(rows.len(), |i| i+1)).max().unwrap_or(0);
                let mut visits = 0;
                cache.retain_revisions(rows.iter().inspect(|_|visits+=1));
                assert_eq!(visits,expected_visits);
                assert_eq!(cache.retention.entries.len(), expected.len());
                assert_eq!(cache.retention.bytes, expected.iter().map(|(_,_,b)| *b).sum::<usize>());
                assert!(cache.retention.bytes<=bytes && cache.retention.entries.len()<=lim);
                write!(out,"{n}:{seed}:{round}:{visits}:{}:",cache.retention.bytes).unwrap();
                for (w, (path,diff,weight)) in cache.retention.entries.iter().zip(expected) {
                    assert_eq!(&w.entry.path,path);
                    assert!(Rc::ptr_eq(&w.entry.diff,diff));
                    assert_eq!(&w.bytes,weight);
                    write!(out,"{:?}:{}:{weight};",path,diff.data()).unwrap();
                }
                writeln!(out).unwrap();
                row_scans+=visits;
                counter+=1;
                rows.reverse();
                if round==0 {cache.release_reader("left");}
                if round==1 {rows.truncate(rows.len().saturating_sub(3));}
                assert!(Arc::ptr_eq(&immutable.commit("abcdef").unwrap(), &saved));
            }
            cache.release_reader("right");
            assert!(cache.retention.entries.is_empty());
            assert_eq!(cache.retention.bytes,0);
        }
    }
    writeln!(out,"cases={counter} visits={row_scans}").unwrap();
}
