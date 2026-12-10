#[cfg(test)]
std::thread_local! {
    static SUM_VISITS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(test)]
mod single_sum_test {
    use super::*;
    use serde_json::json;

    fn rooted_graph(bytes: usize) -> Arc<Value> {
        // Ordinary display-only synthetic SVG strings. No actual renderer process, XML access, file, or assets.
        assert!(bytes < 1024 * 1024);
        Arc::new(
            json!({"type":"svg", "source":format!("<svg><!--{}--></svg>","x".repeat(bytes)),
            "width":640.0,"height":320.0}),
        )
    }

    fn state(cache: &Cache, name: &str) {
        let entries: Vec<_> = cache
            .entries
            .iter()
            .map(|e| {
                let mut owners: Vec<_> = e.owners.iter().map(String::as_str).collect();
                owners.sort_unstable();
                json!({"key":e.key,"bytes":e.bytes,"owners":owners})
            })
            .collect();
        println!("cache:{name}:{}", Value::Array(entries));
    }

    #[test]
    fn size_accounting_is_single_pass_when_multiple_drawings_expire() {
        let after = std::env::var("EXPECT_SINGLE_SUM").unwrap() == "1";
        let large = rooted_graph(1_000_000);
        let mut cache = Cache::default();
        for (i, payload) in [94_000, 94_000, 94_000, 920_000, 920_000, 920_000, 920_000]
            .into_iter()
            .enumerate()
        {
            cache.insert(
                format!("graph-{i}"),
                &format!("view-{i}"),
                rooted_graph(payload),
            );
        }
        let retained = cache.get("graph-5", "extra-owner").unwrap();
        assert_eq!(cache.entries.len(), 7);
        state(&cache, "before-pressure");
        SUM_VISITS.with(|v| v.set(0));
        cache.insert("large".into(), "large-view", Arc::clone(&large));
        let seen = SUM_VISITS.with(|v| v.get());
        state(&cache, "after-pressure");
        assert_eq!(
            cache
                .entries
                .iter()
                .map(|e| e.key.as_str())
                .collect::<Vec<_>>(),
            ["graph-4", "graph-6", "graph-5", "large"]
        );
        assert_eq!(
            seen,
            if after { 8 } else { 30 },
            "summation item visits under byte pressure"
        );
        assert!(Arc::ptr_eq(
            &cache.get("graph-5", "third-owner").unwrap(),
            &retained
        ));
        assert!(Arc::ptr_eq(
            &cache.get("large", "another-view").unwrap(),
            &large
        ));
        cache.closed("extra-owner");
        assert!(Arc::ptr_eq(
            &cache.get("graph-5", "third-owner").unwrap(),
            &retained
        ));
        state(&cache, "owners-still-live");

        let mut cache = Cache::default();
        for n in 0..MAX_ENTRIES {
            cache.insert(
                format!("small-{n}"),
                &format!("view-{n}"),
                rooted_graph(256),
            );
        }
        SUM_VISITS.with(|v| v.set(0));
        cache.insert("last".into(), "last-view", rooted_graph(256));
        assert_eq!(
            SUM_VISITS.with(|v| v.get()),
            8,
            "entry-count eviction should not add work"
        );
        assert_eq!(cache.entries.len(), 8);
        assert_eq!(cache.entries.front().unwrap().key, "small-1");
        assert_eq!(cache.entries.back().unwrap().key, "last");
        state(&cache, "entry-count-only");
        println!("visits:pressure={seen};entry_count_only=8");
    }
}
