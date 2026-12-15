// Compile the exact published wire types, edge projector and Mermaid consumer.
#![allow(dead_code)]
mod contracts {
    include!("tool_source.rs");
}
mod core {
    include!("topology.rs");
}
mod edges;
mod helpers;
mod mermaid;

use crate::core::{ModuleTopology, SlotTopology, ToolTopology, TopologyEdge, TopologySnapshot};
use std::collections::BTreeMap;
use std::io::{self, Write};

type Buckets = BTreeMap<(String, String, &'static str), Vec<String>>;

fn add(buckets: &mut Buckets, from: String, to: String, kind: &'static str, label: &str) {
    let labels = buckets.entry((from, to, kind)).or_default();
    if labels.last().map(String::as_str) != Some(label) {
        labels.push(label.into());
    }
}

fn oracle(
    selected: &BTreeMap<String, String>,
    modules: &[ModuleTopology],
    tools: &[ToolTopology],
) -> Vec<TopologyEdge> {
    // Group by the published order key first; keep sequential distinct
    // labels within each bucket. No sorting or equality method under test.
    let mut buckets = BTreeMap::new();
    for (slot, chosen) in selected {
        add(
            &mut buckets,
            "config".into(),
            format!("slot:{slot}"),
            "selects",
            chosen,
        );
    }
    for module in modules {
        let status = if module.active {
            ["active_module", "active"]
        } else {
            ["available_module", "available"]
        };
        add(
            &mut buckets,
            format!("slot:{}", module.slot),
            format!("module:{}:{}", module.slot, module.id),
            status[0],
            status[1],
        );
    }
    for (from, to, label) in [
        ("slot:workflow", "slot:context", "builds context"),
        ("slot:workflow", "slot:hook", "typed contributions"),
        ("slot:workflow", "slot:model", "model call"),
        ("slot:workflow", "slot:policy", "approval gate"),
        ("slot:hook", "tools", "tool selection"),
        ("slot:policy", "tools", "execution policy"),
    ] {
        add(&mut buckets, from.into(), to.into(), "runtime", label);
    }
    for tool in tools {
        let endpoint = format!("tool:{}", tool.name);
        if tool.enabled {
            add(
                &mut buckets,
                "config".into(),
                endpoint.clone(),
                "enables",
                "enabled",
            );
        }
        add(
            &mut buckets,
            "tools".into(),
            endpoint,
            "registered_tool",
            if tool.enabled {
                "enabled"
            } else {
                "registered"
            },
        );
    }
    buckets
        .into_iter()
        .flat_map(|((from, to, kind), labels)| {
            labels.into_iter().map(move |label| TopologyEdge {
                from: from.clone(),
                to: to.clone(),
                kind: kind.into(),
                label: Some(label),
            })
        })
        .collect()
}

fn frame(output: &mut impl Write, bytes: &[u8]) {
    output
        .write_all(&(bytes.len() as u64).to_be_bytes())
        .unwrap();
    output.write_all(bytes).unwrap();
}
fn inspect(
    output: &mut impl Write,
    index: usize,
    mut snapshot: TopologySnapshot,
    bindings: BTreeMap<String, String>,
) -> (usize, usize) {
    let wanted = oracle(&bindings, &snapshot.modules, &snapshot.tools);
    let actual = edges::build_edges(&bindings, &snapshot.modules, &snapshot.tools);
    assert!(
        actual == wanted,
        "stable complete edge comparison failed at case {index}"
    );
    let edge_count = actual.len();
    let repeated_labels = actual
        .windows(2)
        .filter(|edges| {
            edges[0].from == edges[1].from
                && edges[0].to == edges[1].to
                && edges[0].kind == edges[1].kind
                && edges[0].label != edges[1].label
        })
        .count();
    snapshot.edges = actual;
    let bytes = serde_json::to_vec(&snapshot).unwrap();
    let decoded: TopologySnapshot = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(decoded, snapshot);
    frame(output, &bytes);
    frame(
        output,
        mermaid::render_topology_mermaid(&snapshot).as_bytes(),
    );
    (edge_count, repeated_labels)
}

fn original_case(i: usize) -> (TopologySnapshot, BTreeMap<String, String>) {
    let slots = [
        "workflow",
        "context",
        "model",
        "policy",
        "hook",
        "tools",
        "a:b",
        "a",
        "",
        "候補\r\n\":",
    ];
    let providers = [
        "m", "ß", "", "m:other", "m-other", "首#/b", "配::", "::x", "末尾", " ",
    ];
    let tool_names = [
        "rg",
        "rg-old",
        "β",
        "",
        "tool:",
        "a:b",
        "a",
        "t:é",
        "e\u{0301}",
        "#quot;",
        "\\",
    ];
    let tools_count = [0, 1, 2, 3, 6, 7, 15, 24, 31, 64, 93, 130][i % 12];
    let choose = |j: usize| slots[(i * (j + 1) + j * j) % slots.len()];
    let provider = |j: usize| providers[((i + 11) * (j + 7) + j * j + j) % providers.len()];
    let modules = (0..(i * 131 % 37))
        .map(|j| ModuleTopology {
            id: provider(j).into(),
            slot: choose(j).into(),
            active: (i + j) % 3 == 0,
            ..Default::default()
        })
        .collect();
    let tools = (0..tools_count)
        .map(|j| ToolTopology {
            name: tool_names[(i * (j + 1) + j * 7) % tool_names.len()].into(),
            enabled: (i >> (j % 9)) & 1 != 0,
            registered: j % 3 != 0,
            ..Default::default()
        })
        .collect();
    let mut bindings = BTreeMap::new();
    let slots = (0..(i % slots.len()))
        .map(|j| {
            let id = choose(j);
            let active_module = (j % 3 == i % 3).then(|| provider(j).to_owned());
            if let Some(value) = &active_module {
                bindings.insert(id.into(), value.to_owned());
            }
            SlotTopology {
                id: id.into(),
                title: id.into(),
                category: ["pipeline", "orchestrator", "registry", "custom"][j % 4].into(),
                order: ((i + j) % 8) as u32,
                active_module,
                ..Default::default()
            }
        })
        .collect();
    (
        TopologySnapshot {
            profile: provider(i % 11).into(),
            slots,
            modules,
            tools,
            ..Default::default()
        },
        bindings,
    )
}

fn main() {
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut cases = 0;
    let mut edges = 0;
    let mut labels = 0;
    // Exhaustively cover bit-alternating labels with the same emitted key.
    for width in 0..10_u32 {
        for bits in 0..(1_usize << width) {
            let tools = (0..width)
                .map(|bit| ToolTopology {
                    name: "same".into(),
                    enabled: bits & (1 << bit) != 0,
                    registered: true,
                    ..Default::default()
                })
                .collect();
            let sample = TopologySnapshot {
                tools,
                ..Default::default()
            };
            let (de, dl) = inspect(&mut output, cases, sample, BTreeMap::new());
            edges += de;
            labels += dl;
            cases += 1;
        }
    }
    for i in 0..3072 {
        let (snapshot, bindings) = original_case(i);
        let (de, dl) = inspect(&mut output, cases, snapshot, bindings);
        edges += de;
        labels += dl;
        cases += 1;
    }
    output.flush().unwrap();
    eprintln!("topologies={cases} edges={edges} distinct_adjacent_label_pairs={labels}");
}
