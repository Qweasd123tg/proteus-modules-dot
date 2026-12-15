#![allow(dead_code, unused_mut)]
use std::fmt::Write as _;
use std::io::{self, Write};
use toml_edit::{DocumentMut, Item};

mod toml_fields;

// Synthetic values supplied to the exact source-write excerpt. Profile
// authorization, include processing, model selection and disk I/O are outside it.
struct Permission {
    mode: &'static str,
}
struct AgentControl {
    surface: String,
}
struct Tools {
    enabled: Vec<String>,
}
struct Fixture {
    permissions: Permission,
    agent_control: AgentControl,
    tools: Tools,
}
fn permission_mode_str(value: &'static str) -> String {
    value.to_owned()
}

include!("projection.rs");

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Kind {
    Absent,
    Placeholder,
    Scalar,
    Array,
    ArrayTable,
    Table,
    Inline,
    Dotted,
}

const KINDS: [Kind; 8] = [
    Kind::Absent,
    Kind::Placeholder,
    Kind::Scalar,
    Kind::Array,
    Kind::ArrayTable,
    Kind::Table,
    Kind::Inline,
    Kind::Dotted,
];
const SECTIONS: [&str; 3] = ["permissions", "agent_control", "tools"];

fn fixture(shapes: [Kind; 3], seed: usize) -> DocumentMut {
    let mut root = String::from("# authored profile, keep comment\ninclude = ['base.toml']\n");
    let mut tail = String::from(
        "\n[unrelated]\ntext = 'retain unrelated' # unchanged\n\n[modules.hook_events]\nexample = ['before_model'] # authored filter\n",
    );
    for (index, key) in SECTIONS.into_iter().enumerate() {
        let authored = format!("original {seed} {key} \\ 字");
        match shapes[index] {
            Kind::Absent | Kind::Placeholder => {}
            Kind::Scalar => writeln!(root, "{key} = {seed}  # obsolete scalar").unwrap(),
            Kind::Array => writeln!(root, "{key} = ['legacy', 'other'] # obsolete list").unwrap(),
            Kind::ArrayTable => {
                writeln!(tail, "\n[[\"{key}\"]]\nkeep = '{authored}' # obsolete array row").unwrap()
            }
            Kind::Table => writeln!(
                tail,
                "\n# authored section\n[\"{key}\"]\n  keep  =  '{authored}'  # preserved sibling\n  nested = {{ x = 'retained', z = true }}"
            ).unwrap(),
            Kind::Inline => writeln!(
                root,
                "\"{key}\"  =  {{   keep = '{authored}' , nested = {{ x = 'retained', z = true }}   }} # preserved inline"
            ).unwrap(),
            Kind::Dotted => writeln!(
                root,
                "{key} . keep  =  '{authored}'  # preserved dotted\n{key}.nested = {{ x = 'retained', z = true }}"
            ).unwrap(),
        }
    }
    root.push_str(&tail);
    let mut doc: DocumentMut = root.parse().unwrap();
    for (index, key) in SECTIONS.into_iter().enumerate() {
        if shapes[index] == Kind::Placeholder {
            doc.as_table_mut().insert(key, Item::None);
        }
    }
    doc
}

fn managed(n: usize) -> DocumentMut {
    let mut source = String::from("[addons]\nlabel = 'fixture only'\n");
    if n == 0 {
        source.push_str("\n[tools]\nmcp_servers = []\n");
    }
    for i in 0..n {
        writeln!(source, "\n[[tools.mcp_servers]]\nname = 'local-{i}'").unwrap();
    }
    source.parse().unwrap()
}
fn config(seed: usize) -> Fixture {
    Fixture {
        permissions: Permission {
            mode: ["normal", "read_only", "yolo", "plan"][seed % 4],
        },
        agent_control: AgentControl {
            surface: ["minimal", "tasks", "none", "full"][seed % 4].into(),
        },
        tools: Tools {
            enabled: match seed % 4 {
                0 => vec![],
                1 => vec!["read_file".into()],
                2 => vec!["rg".into(), "résumé\\ test".into(), "候補".into()],
                _ => vec!["literal \"colon:\"".into(), "a\tb".into(), "rg".into()],
            },
        },
    }
}
fn check(
    before: &DocumentMut,
    doc: &DocumentMut,
    shapes: [Kind; 3],
    config: &Fixture,
    servers: usize,
) {
    for (key, kind) in SECTIONS.into_iter().zip(shapes) {
        let found = doc.get(key).expect("saved managed section exists");
        assert!(found.is_table_like());
        if matches!(kind, Kind::Table | Kind::Dotted | Kind::Inline) {
            let original = before[key].get("keep").unwrap();
            let preserved = found.get("keep").and_then(Item::as_str);
            assert_eq!(
                preserved,
                original.as_str(),
                "authored sibling lost: {key}/{kind:?}"
            );
            assert_eq!(
                found.get("nested").unwrap().to_string(),
                before[key]["nested"].to_string()
            );
        } else {
            assert!(
                found.get("keep").is_none(),
                "malformed section migrated a sibling"
            );
        }
        assert_eq!(found.is_inline_table(), kind == Kind::Inline);
        if let Some(table) = found.as_table() {
            assert_eq!(table.is_dotted(), kind == Kind::Dotted);
        }
    }
    assert_eq!(
        doc["permissions"]["mode"].as_str(),
        Some(config.permissions.mode)
    );
    assert_eq!(
        doc["agent_control"]["surface"].as_str(),
        Some(config.agent_control.surface.as_str())
    );
    let enabled: Vec<_> = doc["tools"]["enabled"]
        .as_array()
        .unwrap()
        .iter()
        .map(|value| value.as_str().unwrap())
        .collect();
    assert_eq!(enabled, config.tools.enabled);
    let mcp = &doc["tools"]["mcp_servers"];
    if servers == 0 || shapes[2] == Kind::Inline {
        assert_eq!(mcp.as_array().unwrap().len(), servers);
    } else {
        assert_eq!(mcp.as_array_of_tables().unwrap().len(), servers);
    }
    assert_eq!(doc["addons"]["label"].as_str(), Some("fixture only"));
    for key in ["include", "unrelated", "modules"] {
        assert_eq!(doc[key].to_string(), before[key].to_string());
    }
}
fn frame(out: &mut impl Write, text: &str) {
    out.write_all(&(text.len() as u64).to_be_bytes()).unwrap();
    out.write_all(text.as_bytes()).unwrap();
}
fn main() {
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut cases = 0;
    let mut edits = 0;
    let mut preserved = 0;
    let mut converted = 0;
    for a in KINDS {
        for b in KINDS {
            for c in KINDS {
                let shapes = [a, b, c];
                for seed in 0..4 {
                    let mut document = fixture(shapes, seed);
                    for j in 0..2 {
                        let before = document.clone();
                        let selection = config(seed + j);
                        let servers = (seed + j) % 3;
                        let mut defaults = managed(servers);
                        project(&mut document, &selection, &mut defaults);
                        let expected_shapes = if j == 0 {
                            shapes
                        } else {
                            shapes.map(|k| {
                                if matches!(k, Kind::Inline | Kind::Dotted | Kind::Table) {
                                    k
                                } else {
                                    Kind::Table
                                }
                            })
                        };
                        // On the second edit a section created from a malformed
                        // value is now a valid table, but had no authored sibling.
                        if j == 0 {
                            check(&before, &document, expected_shapes, &selection, servers);
                        } else {
                            for (i, key) in SECTIONS.into_iter().enumerate() {
                                assert_eq!(
                                    document[key].is_inline_table(),
                                    shapes[i] == Kind::Inline
                                );
                                assert_eq!(
                                    document[key].get("keep").map(Item::to_string),
                                    before[key].get("keep").map(Item::to_string)
                                );
                            }
                            assert_eq!(
                                document["permissions"]["mode"].as_str(),
                                Some(selection.permissions.mode)
                            );
                            assert_eq!(
                                document["agent_control"]["surface"].as_str(),
                                Some(selection.agent_control.surface.as_str())
                            );
                        }
                        let bytes = document.to_string();
                        let reparsed: DocumentMut = bytes.parse().unwrap();
                        assert_eq!(reparsed.to_string(), bytes);
                        frame(&mut out, &bytes);
                        edits += 1;
                        preserved += shapes
                            .iter()
                            .filter(|v| matches!(v, Kind::Table | Kind::Inline | Kind::Dotted))
                            .count();
                        converted += usize::from(servers != 0 && shapes[2] == Kind::Inline);
                    }
                    cases += 1;
                }
            }
        }
    }
    out.flush().unwrap();
    eprintln!(
        "documents={cases} edits={edits} table_siblings={preserved} mcp_inline_conversions={converted}"
    );
}
