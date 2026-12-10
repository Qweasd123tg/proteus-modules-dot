#![allow(dead_code)]
use std::{cell::Cell, hint::black_box, time::Instant};

mod core {
    #[derive(Default, Clone)]
    pub struct TopologySnapshot {
        pub profile: String,
        pub permission_mode: String,
        pub module_epoch: u64,
        pub cwd: String,
        pub config_path: Option<String>,
        pub hooks: Vec<String>,
        pub slots: Vec<SlotTopology>,
        pub modules: Vec<ModuleTopology>,
        pub tools: Vec<ToolTopology>,
        pub edges: Vec<TopologyEdge>,
        pub warnings: Vec<Warning>,
    }
    #[derive(Default, Clone)]
    pub struct SlotTopology {
        pub id: String,
        pub required: bool,
        pub order: u32,
        pub active_module: Option<String>,
    }
    #[derive(Clone)]
    pub struct ModuleTopology {
        pub slot: String,
        pub id: String,
        pub source: Source,
    }
    #[derive(Clone)]
    pub struct Source(pub &'static str);
    impl Source { pub fn kind(&self) -> &'static str { self.0 } }
    #[derive(Clone)]
    pub struct ToolTopology {
        pub name: String,
        pub source: String,
        pub safety: String,
        pub enabled: bool,
        pub registered: bool,
    }
    #[derive(Clone)]
    pub struct TopologyEdge { pub from: String, pub to: String, pub kind: String }
    #[derive(Clone)]
    pub struct Warning { pub severity: String, pub message: String }
}
mod original { mod helpers; pub mod map; }
mod candidate { mod helpers; pub mod map; }

thread_local! { static COMPARISONS: Cell<u64> = const { Cell::new(0) }; }

#[inline(always)]
fn comparison(value: bool) -> bool {
    if cfg!(count_comparisons) {
        COMPARISONS.with(|n| n.set(n.get() + 1));
    }
    value
}

fn fixture(slots: usize, each: usize) -> core::TopologySnapshot {
    use core::*;
    let mut snapshot = TopologySnapshot::default();
    for i in 0..slots {
        let id = format!("slot-{i:04}");
        snapshot.slots.push(SlotTopology {
            id: id.clone(),
            required: i%2==0,
            order: i as u32,
            active_module: Some(format!("model-{i:04}-{:04}", each / 2)),
        });
        for j in 0..each {
            let module_id = format!("model-{i:04}-{j:04}");
            snapshot.modules.push(ModuleTopology {
                slot: id.clone(),
                id: module_id.clone(),
                source: Source(if j%2==0 {"builtin"} else {"process"}),
            });
            snapshot.edges.push(TopologyEdge {
                from: format!("slot:{id}"),
                to: format!("module:{id}:{module_id}"),
                kind: "available_module".into(),
            });
        }
    }
    snapshot
}

fn time(f: fn(&core::TopologySnapshot) -> String, x: &core::TopologySnapshot, n: usize) -> f64 {
    let start = Instant::now();
    for _ in 0..n {
        black_box(f(black_box(x)));
    }
    start.elapsed().as_nanos() as f64 / n as f64
}
fn counts(f: fn(&core::TopologySnapshot) -> String, x: &core::TopologySnapshot) -> u64 {
    COMPARISONS.with(|n| n.set(0));
    black_box(f(x).len());
    COMPARISONS.with(Cell::get)
}

fn main() {
    let before = original::map::render_topology_map;
    let after = candidate::map::render_topology_map;
    println!("slots modules order before after");
    for (slots, each) in [(1,40), (6,4), (30,20), (120,25)] {
        let sorted = fixture(slots, each);
        let mut unsorted = sorted.clone();
        unsorted.modules.rotate_left(each);
        assert_eq!(before(&sorted), after(&sorted));
        assert_eq!(before(&unsorted), after(&unsorted));
        assert_eq!(after(&sorted), after(&unsorted));
        for (order, snapshot) in [("grouped", &sorted), ("fallback", &unsorted)] {
            if cfg!(count_comparisons) {
                println!("{slots} {} {order} {} {}", slots*each, counts(before, snapshot), counts(after, snapshot));
            } else {
                let rounds = (5000 / slots).max(15);
                let mut old = Vec::new();
                let mut new = Vec::new();
                for i in 0..9 {
                    if i%2==0 {
                        old.push(time(before,snapshot,rounds)); new.push(time(after,snapshot,rounds));
                    } else {
                        new.push(time(after,snapshot,rounds)); old.push(time(before,snapshot,rounds));
                    }
                }
                old.sort_by(f64::total_cmp);
                new.sort_by(f64::total_cmp);
                println!("{slots} {} {order} {:.0} {:.0}", slots*each, old[4], new[4]);
            }
        }
    }
}
