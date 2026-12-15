// Independent LRU and owner oracle; compare private key order as well as observable roots.
use serde_json::Value;
use std::collections::BTreeMap;
use std::sync::{Arc, Weak};
const BUDGET: usize = 4 * 1024 * 1024;
const ENTRIES: usize = 8;

mod cache {
    include!(env!("CACHE_SRC"));
    impl Cache {
        pub fn order(&self) -> Vec<(&str, usize)> {
            self.entries
                .iter()
                .map(|row| (row.key.as_ref(), row.bytes))
                .collect()
        }
    }
}

struct Row {
    key: String,
    bytes: usize,
    id: usize,
    root: Weak<Value>,
}

#[derive(Default)]
struct Oracle {
    cache: cache::Cache,
    views: BTreeMap<usize, Option<usize>>,
    lru: Vec<Row>,
    retired: Vec<Weak<Value>>,
    steps: usize,
    missed: usize,
    hits: usize,
    failed: usize,
    oversized: usize,
    evictions: usize,
    closes: usize,
}

fn freed(retired: &mut Vec<Weak<Value>>) {
    for former in retired.drain(..) {
        assert!(former.upgrade().is_none(), "retired root still alive");
    }
}

impl Oracle {
    fn release(&mut self, view: usize) {
        if let Some(Some(id)) = self.views.remove(&view)
            && !self.views.values().any(|v| *v == Some(id))
            && let Some(i) = self.lru.iter().position(|e| e.id == id)
        {
            self.retired.push(self.lru.remove(i).root);
        }
    }

    fn verify(&mut self, view: usize, action: &str, id: usize) {
        freed(&mut self.retired);
        assert_eq!(self.cache.has_views(), !self.views.is_empty());
        assert_eq!(
            self.cache.order(),
            self.lru
                .iter()
                .map(|r| (r.key.as_str(), r.bytes))
                .collect::<Vec<_>>()
        );
        for row in &self.lru {
            assert_eq!(
                row.root.strong_count(),
                1,
                "cache must be sole remaining owner"
            );
        }
        println!(
            "{} {view} {action} {id} {} {}",
            self.steps,
            self.views.len(),
            self.lru.len()
        );
    }

    fn close(&mut self, view: usize) {
        self.steps += 1;
        self.closes += 1;
        self.release(view);
        self.cache.closed(&format!("окно-{view}"));
        self.verify(view, "close", 0);
    }

    fn resolve(&mut self, view: usize, key: String, bytes: usize, reject: bool) {
        self.steps += 1;
        let id = self.steps;
        let hit = self
            .lru
            .iter()
            .position(|r| r.key == key)
            .map(|i| self.lru.remove(i));
        self.release(view);
        let mut called = false;
        let mut produced = None;
        let answer = self
            .cache
            .resolve(key.clone(), &format!("окно-{view}"), |k| {
                called = true;
                freed(&mut self.retired);
                if reject {
                    anyhow::bail!("test refusal");
                }
                let root = Arc::new(Value::String("x".repeat(bytes - k.len() - 2)));
                produced = Some(Arc::downgrade(&root));
                Ok((k, root))
            });
        assert_eq!(called, hit.is_none());
        let (action, chosen) = if let Some(row) = hit {
            self.hits += 1;
            let root = answer.unwrap();
            assert!(Arc::ptr_eq(&root, &row.root.upgrade().unwrap()));
            let picked = row.id;
            self.views.insert(view, Some(picked));
            self.lru.push(row);
            ("hit", picked)
        } else if reject {
            self.failed += 1;
            assert_eq!(answer.unwrap_err().to_string(), "test refusal");
            ("fail", 0)
        } else {
            let weak = produced.unwrap();
            let root = answer.unwrap();
            assert!(Arc::ptr_eq(&root, &weak.upgrade().unwrap()));
            if bytes > BUDGET {
                self.oversized += 1;
                self.views.insert(view, None);
                self.retired.push(weak);
                ("uncached", id)
            } else {
                self.missed += 1;
                self.views.insert(view, Some(id));
                self.lru.push(Row {
                    key,
                    bytes,
                    id,
                    root: weak,
                });
                while self.lru.len() > ENTRIES
                    || self.lru.iter().map(|r| r.bytes).sum::<usize>() > BUDGET
                {
                    self.evictions += 1;
                    let row = self.lru.remove(0);
                    self.retired.push(row.root);
                    for owner in self.views.values_mut() {
                        if *owner == Some(row.id) {
                            *owner = None;
                        }
                    }
                }
                ("new", id)
            }
        };
        self.verify(view, action, chosen);
    }
}

fn main() {
    let mut o = Oracle::default();
    for i in 0..128 {
        o.resolve(i, "shared".into(), 64, false);
    }
    for i in 128..136 {
        o.resolve(i, format!("k{i}"), 128, false);
    }
    for i in 128..136 {
        o.close(i);
    }
    for i in 0..128 {
        o.resolve(i, format!("same{}", i % 2), 64, false);
    }
    for i in 0..128 {
        o.close(i);
    }
    for (i, n) in [
        64,
        BUDGET - 64,
        BUDGET,
        BUDGET + 1,
        BUDGET - 1,
        BUDGET + 1,
        512,
    ]
    .into_iter()
    .enumerate()
    {
        o.resolve(i % 4, format!("limit{i}"), n, false);
    }
    for i in 0..8 {
        o.close(i);
    }
    for n in [1, 2, 8, 16, 64] {
        let mut r = 0x123456789abcdef0u64;
        for _ in 0..4096 {
            r ^= r << 13;
            r ^= r >> 7;
            r ^= r << 17;
            let v = (r as usize) % n;
            if r % 7 == 0 {
                o.close(v);
            } else {
                let k = (r >> 13) % 13;
                o.resolve(v, format!("id-{k}"), k as usize * 16 + 32, r % 11 == 0);
            }
        }
        for i in 0..n {
            o.close(i);
        }
        assert!(!o.cache.has_views());
    }
    println!(
        "steps={} hits={} inserts={} errors={} oversize={} evicted={} closes={}",
        o.steps, o.hits, o.missed, o.failed, o.oversized, o.evictions, o.closes
    );
}
