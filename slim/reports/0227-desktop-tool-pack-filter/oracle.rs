// The catalog is the real headless source; only GPUI rendering becomes a row trace.
#![allow(dead_code, unused_imports)]
mod settings;
use settings::catalog::{self, ToolQuery};
use proteus_contracts::{app_protocol::config_builder::*, contracts::ProcessToolOwner};
use std::{cell::Cell, collections::HashSet, io::Write, marker::PhantomData};
thread_local! {
    static LOOKUPS: Cell<usize> = const { Cell::new(0) };
    static OWNERS: Cell<usize> = const { Cell::new(0) };
}
fn find_tool<'a>(s: &'a ConfigBuilderSnapshot, name: &str) -> Option<&'a ConfigBuilderTool> {
    LOOKUPS.with(|v| v.set(v.get() + 1));
    catalog::find_tool(s, name)
}
fn tool_pack<'a>(s: &'a ConfigBuilderSnapshot, name: &str) -> Option<(&'a ConfigBuilderPlugin, &'a ConfigBuilderToolPack)> {
    OWNERS.with(|v| v.set(v.get() + 1));
    catalog::tool_pack(s, name)
}
#[derive(Clone, Debug, Eq, PartialEq)]
enum Row { Header(String, String), Known(String, String), Missing(String), Empty, Params(String) }
type AnyElement = Vec<Row>;
// Same algorithm as ui/settings/widgets.rs::hashed_id, without the GPUI ElementId.
fn key_hash(key: impl std::hash::Hash) -> u64 {
    use std::hash::{DefaultHasher, Hasher};
    let mut state = DefaultHasher::new();
    key.hash(&mut state);
    state.finish()
}
struct Context<T>(PhantomData<T>);
struct View<'a> { source: Option<&'a ConfigBuilderSnapshot>, tool_query: ToolQuery }
impl View<'_> {
    fn snapshot(&self) -> Option<&ConfigBuilderSnapshot> { self.source }
    fn tool_row(&self, t: &ConfigBuilderTool, _: &Context<Self>) -> Row {
        Row::Known(t.name.clone(), t.description.clone())
    }
}
fn card<T>(rows: Vec<Row>, _: &Context<T>) -> AnyElement { rows }
include!("extracted.rs");

fn pack(id: &str, list: &[&str]) -> ConfigBuilderToolPack {
    ConfigBuilderToolPack { id: id.into(), tools: list.iter().map(|v|v.to_string()).collect() }
}
fn plugin(id: &str, packs: Vec<ConfigBuilderToolPack>) -> ConfigBuilderPlugin {
    ConfigBuilderPlugin { id: id.into(), command: "synthetic".into(), description: None, icon: None, exports: Vec::new(), tool_packs: packs }
}
fn tool(name: &str, description: &str, owner: Option<(&str,&str)>) -> ConfigBuilderTool {
    ConfigBuilderTool { name: name.into(), description: description.into(),
        owner: owner.map(|(c,m)| ProcessToolOwner{component_id: c.into(),module_id:m.into()}),
        ..Default::default() }
}
fn render(source: Option<&ConfigBuilderSnapshot>, q: &str) -> Vec<Vec<Row>> {
    View {source, tool_query: ToolQuery::new(q)}.tools_page(&Context(PhantomData))
}
#[test]
fn sparse_and_hidden_packs() {
    use Row::*;
    assert!(render(None, "").is_empty());
    let s = ConfigBuilderSnapshot {
        plugins: vec![
            plugin("a", vec![pack("p", &["lost","lost","x","y","x","z"]),pack("e", &[])]),
            plugin("b", vec![pack("p", &["x","y","y","z"])]),
        ],
        tools: vec![tool("x","first",None),tool("x","ignored",None),
                    tool("y","Second",Some(("b","p"))),tool("z","unplaced",Some(("gone","p")))],
        ..Default::default()
    };
    let all = render(Some(&s), "  ");
    assert_eq!(all, vec![
        vec![Header("a".into(),"p".into()),Missing("lost".into()), Known("x".into(),"first".into()),Params("p".into())],
        vec![Header("a".into(),"e".into()),Empty,Params("e".into())],
        vec![Header("b".into(),"p".into()),Known("y".into(),"Second".into()),Params("p".into())],
    ]);
    assert_eq!(render(Some(&s)," y SecOND "),vec![all[2].clone()]);
    for q in ["unplaced","lost","ignored","no match"] {assert!(render(Some(&s),q).is_empty());}
}

#[test]
fn repeated_names_do_not_repeat_visible_rows_or_matching_work() {
    let s = ConfigBuilderSnapshot {
        plugins: vec![plugin("a", vec![pack("p", &vec!["x"; 10_000])])],
        tools: vec![tool("x", "first", None)],
        ..Default::default()
    };
    for (q, max_ui_lookups, max_owner_tests) in [("",1,1), ("x",2,2), ("not listed",10_000,0)] {
        LOOKUPS.with(|v| v.set(0)); OWNERS.with(|v| v.set(0));
        let rows = render(Some(&s), q);
        if q == "not listed" {
            assert!(rows.is_empty());
        } else {
            assert_eq!(rows, vec![vec![Row::Header("a".into(), "p".into()),
                Row::Known("x".into(),"first".into()),Row::Params("p".into())]]);
        }
        let calls = (LOOKUPS.with(Cell::get), OWNERS.with(Cell::get));
        println!("{q:?} with 10000 copies: find_tool={}, tool_pack={}", calls.0, calls.1);
        assert!(calls.0 <= max_ui_lookups && calls.1 <= max_owner_tests);
    }
}

#[test]
fn complete_pack_matrix() {
    let mut out = std::io::BufWriter::new(std::fs::File::create("rows.txt").unwrap());
    LOOKUPS.with(|v| v.set(0)); OWNERS.with(|v| v.set(0));
    let mut counts = std::io::BufWriter::new(std::fs::File::create("counts.txt").unwrap());
    let mut count=0;
    for bits in 0..64 {
        for owner in [None,Some(("a","p")),Some(("b","p")),Some(("a","q")),Some(("b","q")),
                      Some(("none","p")),Some(("b","gone")),Some(("","")),Some(("gone","gone"))] {
            let mut left = vec!["x","lost","y","z"];
            if bits & 1 != 0 { left.extend(["x","lost","z","z"]); }
            if bits & 2 != 0 { left.reverse(); }
            let mut ps = vec![pack("p",&left),pack(if bits & 4!=0 {"p"} else {"q"}, &["x","y","lost"]),pack("empty",&[])];
            if bits & 8 != 0 {ps.reverse();}
            let mut plugins=vec![plugin("a",ps),plugin(if bits&16!=0 {"a"} else {"b"},vec![pack("p",&["x","x","z"]),pack("q",&["y","x"])])];
            if bits & 32!=0 {plugins.reverse();}
            let mut tools=vec![tool("x","ВЫБОР ветки",owner),tool("y","Show current status",None),tool("z","query",Some(("gone","gone"))),tool("loose","extra",None)];
            let mut second=tool("x","shadow",None);
            second.runtime_managed=true; second.registered=false;
            if bits & 8!=0 {tools.insert(0,second);} else {tools.push(second);}
            let snap=ConfigBuilderSnapshot{plugins, tools, ..Default::default()};
            for q in [""," \t","x","ветКи выБор","shadow","status y","missing","lost"] {
                let start=(LOOKUPS.with(Cell::get), OWNERS.with(Cell::get));
                let rows=render(Some(&snap),q);
                writeln!(counts,"{} {}", LOOKUPS.with(Cell::get)-start.0, OWNERS.with(Cell::get)-start.1).unwrap();
                writeln!(out,"{count} {rows:?}").unwrap();
                count+=1;
            }
        }
    }
    counts.flush().unwrap(); out.flush().unwrap(); assert_eq!(count,4608);
    println!("Matrix only: UI find_tool={}, UI tool_pack={}", LOOKUPS.with(Cell::get), OWNERS.with(Cell::get));
}
