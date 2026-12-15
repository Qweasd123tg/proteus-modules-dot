// Exact production Mermaid render/formatting modules, fixture-only topology DTOs.
#![allow(dead_code)]
mod core {
    #[derive(Default)]
    pub struct TopologySnapshot {
        pub profile: String,
        pub permission_mode: String,
        pub module_epoch: u64,
        pub config_path: Option<String>,
        pub hooks: Vec<String>,
        pub slots: Vec<SlotTopology>,
        pub modules: Vec<ModuleTopology>,
        pub tools: Vec<ToolTopology>,
        pub warnings: Vec<Warning>,
        pub edges: Vec<TopologyEdge>,
    }
    #[derive(Default)]
    pub struct SlotTopology {
        pub id: String,
        pub order: u32,
        pub category: String,
        pub active_module: Option<String>,
    }
    #[derive(Default)]
    pub struct ModuleTopology {
        pub id: String,
        pub slot: String,
        pub source: ModuleSourceTopology,
    }
    #[derive(Default)]
    pub enum ModuleSourceTopology {
        #[default]
        Builtin,
        Process,
    }
    impl ModuleSourceTopology {
        pub fn kind(&self) -> &'static str {
            match self {
                Self::Builtin => "builtin",
                Self::Process => "process",
            }
        }
    }
    #[derive(Default)]
    pub struct ToolTopology {
        pub name: String,
        pub enabled: bool,
        pub registered: bool,
    }
    pub struct Warning {
        pub severity: String,
        pub message: String,
    }
    pub struct TopologyEdge {
        pub kind: String,
        pub from: String,
        pub to: String,
        pub label: Option<String>,
    }
}

mod helpers;
mod mermaid {
    include!("mermaid.rs");

    // Model the exact old call boundaries for one, two or three pieces; call
    // the new underlying production formatter directly for the same values.
    pub(super) fn write_label<const N: usize>(out: &mut String, parts: [&str; N]) {
        #[cfg(candidate)]
        write!(out, "{}", quoted_node_label(parts)).unwrap();
        #[cfg(not(candidate))]
        {
            if N == 1 {
                write!(out, "{}", quoted_node_label(parts[0])).unwrap();
            } else {
                write!(out, "{}", quoted_node_label(&parts.concat())).unwrap();
            }
        }
    }
}

use core::{SlotTopology, ToolTopology, TopologyEdge, TopologySnapshot};
use std::alloc::{GlobalAlloc, Layout, System};
use std::io::{self, Write};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};

struct Observed;
#[global_allocator]
static ALLOCATOR: Observed = Observed;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static REQUESTED: AtomicUsize = AtomicUsize::new(0);
fn record(size: usize) {
    if ACTIVE.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        REQUESTED.fetch_add(size, Relaxed);
    }
}
unsafe impl GlobalAlloc for Observed {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, bytes: usize) -> *mut u8 {
        record(bytes);
        unsafe { System.realloc(ptr, layout, bytes) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) };
    }
}

#[derive(Default)]
struct Stats {
    samples: usize,
    calls: usize,
    requested: usize,
    retained: usize,
    max_calls: usize,
}
impl Stats {
    fn measure(&mut self, f: impl FnOnce() -> String) -> String {
        CALLS.store(0, Relaxed);
        REQUESTED.store(0, Relaxed);
        ACTIVE.store(true, Relaxed);
        let value = f();
        ACTIVE.store(false, Relaxed);
        let calls = CALLS.load(Relaxed);
        self.samples += 1;
        self.calls += calls;
        self.requested += REQUESTED.load(Relaxed);
        self.retained += value.capacity();
        self.max_calls = self.max_calls.max(calls);
        value
    }
    fn print(&self, group: &str) {
        eprintln!(
            "{group},{},{},{},{},{}",
            self.samples, self.calls, self.requested, self.retained, self.max_calls
        );
    }
}
fn expected(label: &str) -> String {
    if !label.chars().any(|c| matches!(c, '"' | '#' | '&')) {
        return label.to_owned();
    }
    // Independent literal-code oracle over the joined label.
    let mut result = String::new();
    for c in label.chars() {
        match c {
            '"' => result.push_str("#quot;"),
            '#' => result.push_str("#35;"),
            '&' => result.push_str("#38;"),
            ':' => result.push_str("#58;"),
            other => result.push(other),
        }
    }
    result
}
fn frame(out: &mut impl Write, data: &str) {
    out.write_all(&(data.len() as u64).to_be_bytes()).unwrap();
    out.write_all(data.as_bytes()).unwrap();
}
fn label<const N: usize>(out: &mut impl Write, stats: &mut Stats, parts: [&str; N]) {
    let oracle = expected(&parts.concat());
    let mut result = String::with_capacity(oracle.len());
    let actual = stats.measure(move || {
        mermaid::write_label(&mut result, parts);
        result
    });
    assert_eq!(
        actual, oracle,
        "complete label must use encoding decision for all parts: {parts:?}"
    );
    frame(out, &actual);
}
fn labels(out: &mut impl Write, values: &[&str]) {
    let mut one = Stats::default();
    let mut two = Stats::default();
    let mut three = Stats::default();
    label(out, &mut three, ["left:", "<br/>", "right#"]);
    label(out, &mut three, ["left#", "<br/>", "right:"]);
    label(out, &mut three, ["left:", "<br/>", "right:"]);
    for a in values {
        label(out, &mut one, [a]);
        for b in values {
            label(out, &mut two, [a, b]);
            for c in values {
                label(out, &mut three, [a, b, c]);
            }
        }
    }
    for len in [1, 7, 31, 66, 129, 513, 1024, 4096] {
        let x = "前&a:\"".repeat(len);
        let y = "#quot;::β\\".repeat(len);
        label(out, &mut one, [&x]);
        label(out, &mut two, [&x, " final: "]);
        label(out, &mut three, ["left::", &x, &y]);
    }
    one.print("label1");
    two.print("label2");
    three.print("label3");
}
fn graph_cases(out: &mut impl Write, values: &[&str]) {
    let mut groups: [Stats; 3] = Default::default();
    for i in 0..2184 {
        let n = [0, 1, 2, 3, 5, 8, 16, 32, 64][(i / 3) % 9];
        let name = |j| values[(i * (j + 1) + j) % values.len()];
        let flavour = i % 3;
        let punctuation = match flavour {
            0 => "zero:",
            1 => "escaped #quot; & 字",
            _ => "mixed: ",
        };
        let profile = if i % 6 == 0 {
            " \t\r\n".to_owned()
        } else {
            format!("{}{punctuation}", name(0))
        };
        let mut snapshot = TopologySnapshot {
            profile,
            ..Default::default()
        };
        let slot_groups = ["orchestrator", "backends", "pipeline", "registry"];
        snapshot.slots = (0..n)
            .map(|j| SlotTopology {
                id: match j {
                    0 => "workflow".to_owned(),
                    _ => format!("slot-{j}:{punctuation}{}", name(j)),
                },
                order: ((i + j) % 14) as u32,
                category: slot_groups[(i * 7 + j) % slot_groups.len()].to_owned(),
                active_module: (i + j)
                    .is_multiple_of(3)
                    .then(|| format!("module:{j}-{}", name(j + 2))),
            })
            .collect();
        snapshot.tools = (0..(n / 2 + i % 3))
            .map(|j| ToolTopology {
                name: format!("tool-{j}:{punctuation}{}", name(j + 3)),
                enabled: j % 2 == 0,
                registered: (i + j) % 3 != 0,
            })
            .collect();
        for (j, slot) in snapshot.slots.iter().enumerate() {
            let make_link = |kind: &str, label| TopologyEdge {
                from: "config".to_owned(),
                to: format!("slot:{}", slot.id),
                kind: kind.to_owned(),
                label,
            };
            snapshot.edges.push(make_link(
                "runtime",
                Some(format!("edge \"{}\" \\", name(j + 1))),
            ));
            snapshot.edges.push(make_link(
                "runtime",
                Some(format!("edge \"{}\" \\", name(j + 1))),
            ));
            snapshot.edges.push(make_link("uses", None));
        }
        let graph = groups[flavour].measure(|| mermaid::render_topology_mermaid(&snapshot));
        let profile = if snapshot.profile.trim().is_empty() {
            "default"
        } else {
            &snapshot.profile
        };
        assert!(graph.contains(&format!(
            "([\"{}\"])",
            expected(&format!("config<br/>{profile}"))
        )));
        for slot in snapshot.slots.iter().filter(|s| s.category != "registry") {
            let expected = expected(&format!(
                "{}<br/>{}",
                slot.id,
                slot.active_module.as_deref().unwrap_or("missing")
            ));
            assert!(
                graph.contains(&format!("[\"{expected}\"]")),
                "quoted slot {i}: {expected:?}"
            );
        }
        for tool in &snapshot.tools {
            let expected = expected(&tool.name);
            assert!(
                graph.contains(&format!("[\"{expected}\"]")),
                "quoted tool {i}: {expected:?}"
            );
        }
        frame(out, &graph);
    }
    for (group, stats) in groups.iter().enumerate() {
        stats.print(&format!("graph{group}"));
    }
}
fn large_graphs(out: &mut impl Write) {
    let mut stats = Stats::default();
    for n in [1, 2, 7, 63, 127, 1024, 4096, 8192] {
        for (left, right) in [
            ("é:界", "אב:"),
            ("prefix:", "#tail"),
            ("lead&:", "::"),
            ("whitespace\r\n:", "\" quoted:"),
            ("a:#\\:#", "#quot;&amp;:"),
            ("🚧", "‼"),
        ] {
            let profile = left.repeat(n);
            let slot = format!("workflow:{left}").repeat(n);
            let selected = right.repeat(n);
            let tool = format!("tool:{left}{right}").repeat(n);
            let snapshot = TopologySnapshot {
                profile,
                slots: vec![SlotTopology {
                    id: slot,
                    order: 0,
                    category: "pipeline".into(),
                    active_module: Some(selected),
                }],
                tools: vec![ToolTopology {
                    name: tool,
                    registered: true,
                    enabled: true,
                }],
                ..Default::default()
            };
            let graph = stats.measure(|| mermaid::render_topology_mermaid(&snapshot));
            let profile = expected(&format!("config<br/>{}", snapshot.profile));
            let slot = &snapshot.slots[0];
            let slot = expected(&format!(
                "{}<br/>{}",
                slot.id,
                slot.active_module.as_deref().unwrap()
            ));
            let tool = expected(&snapshot.tools[0].name);
            for fragment in [profile, slot, tool] {
                assert!(graph.contains(&format!(r#""{fragment}""#)));
            }
            frame(out, &graph);
        }
    }
    stats.print("graph-large");
}

fn main() {
    let values = [
        "",
        ":",
        "::",
        " ",
        " a : ",
        "a",
        "e\u{0301}",
        "色:",
        "𐍈",
        "\r\n",
        "\0",
        "\t",
        "🔍",
        "x\\y",
        "<br/>",
        "#quot;",
        "#",
        "&",
        "\"",
        "::#:&",
        "a &amp; b",
        "colon-only:",
        "\"",
        "long left:right",
        "quote:\" end",
    ];
    let mut out = io::BufWriter::new(io::stdout().lock());
    labels(&mut out, &values);
    graph_cases(&mut out, &values);
    large_graphs(&mut out);
    out.flush().unwrap();
}
