// Build in a scratch directory next to old/{map,helpers}.rs and new/{map,helpers}.rs.
// Each side's mod.rs declares both files and reexports render_topology_map.
mod core {
    pub use proteus_contracts::app_protocol::topology::*;
}
mod new;
mod old;

use core::{ModuleTopology, SlotTopology, TopologySnapshot};

fn main() {
    let names = ["", "-", "active", "另一个", "space name", "second", "second", "more", "也"];
    let mut n = 0;
    for count in 0..=names.len() {
        for rotate in 0..names.len() {
            for active in [None, Some("-"), Some("active"), Some("missing")] {
                let mut snapshot = TopologySnapshot {
                    slots: vec![
                        SlotTopology { id: "z".into(), order: 10, active_module: active.map(str::to_owned), ..Default::default() },
                        SlotTopology { id: "first".into(), order: 1, ..Default::default() },
                        SlotTopology { id: "a".into(), order: 10, active_module: Some("active".into()), ..Default::default() },
                    ],
                    ..Default::default()
                };
                for i in 0..count {
                    let id = names[(i + rotate) % names.len()];
                    for slot in ["z", "a", "unlisted"] {
                        snapshot.modules.push(ModuleTopology { slot: slot.into(), id: id.into(), ..Default::default() });
                    }
                }
                assert_eq!(old::render_topology_map(&snapshot), new::render_topology_map(&snapshot));
                n += 1;
            }
        }
    }
    println!("{n} byte-identical topology maps");
}
