use super::{PAGE_ROWS, RemoteCacheSource, RemoteSessionStore, Trace, hash, pages};
use pages::{Section, append_section, extend_known_section, read_section, write_transcript};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::io::{self, Write};

const BUDGET: usize = 4 * 1024 * 1024;
const CAP: usize = crate::contracts::SESSION_STORAGE_MAX_CACHE_BYTES;
#[derive(Default)]
struct Counts {
    cases: usize,
    refused: usize,
    reads: usize,
    writes: usize,
    packed: usize,
}
fn frame<T: Serialize>(out: &mut impl Write, value: &T) {
    let bytes = serde_json::to_vec(value).unwrap();
    out.write_all(&(bytes.len() as u64).to_be_bytes()).unwrap();
    out.write_all(&bytes).unwrap();
}
fn receipt(
    name: &str,
    store: &RemoteSessionStore,
    section: Option<&Section>,
    stats: &mut Counts,
    out: &mut impl Write,
) {
    let trace = store.take_trace();
    stats.cases += 1;
    if let Some(result) = section {
        let doc = serde_json::to_value(result).unwrap();
        stats.packed += usize::from(doc.get("packs").is_some());
    } else {
        stats.refused += 1;
    }
    stats.reads += trace
        .iter()
        .filter(|r| matches!(r, Trace::Read(..)))
        .count();
    stats.writes += trace
        .iter()
        .filter(|r| matches!(r, Trace::Write(..)))
        .count();
    frame(out, &(name, section, trace));
}
fn source() -> RemoteCacheSource {
    RemoteCacheSource { snapshot: 17 }
}
fn test_rows(first: usize, count: usize) -> Vec<String> {
    (first..first + count)
        .map(|i| {
            format!(
                "{i:04} {} \"\\\n界: ＼ 🦀 {}",
                "shared ".repeat(i % 5),
                i % 13
            )
        })
        .collect()
}
fn assert_section(
    store: &RemoteSessionStore,
    expected: &[String],
    result: &Section,
    stream: &mut impl Write,
) {
    assert_eq!(result.rows, expected.len(), "row ownership changed");
    let loaded: Vec<String> = read_section(store, result, 0, expected.len()).unwrap();
    assert_eq!(loaded, expected);
    let hashes = loaded
        .iter()
        .map(|row| hash(&json!(row)).unwrap())
        .collect::<Vec<_>>();
    frame(stream, &(hashes, store.take_trace()));
}
fn normal(stats: &mut Counts, out: &mut impl Write) {
    for n in [
        0, 1, 2, 49, 50, 51, 72, 99, 100, 101, 149, 150, 151, 400, 601,
    ] {
        let base = test_rows(0, n);
        for added in [0, 1, 2, 17, 49, 50, 51, 104] {
            let suffix = test_rows(n, added);
            let expected = [base.as_slice(), &suffix].concat();
            for mode in 0..2 {
                let store = RemoteSessionStore::fixture();
                let head = write_transcript(&store, &source(), &base).unwrap();
                store.take_trace();
                let after = if mode == 0 {
                    append_section(&store, &source(), head, &suffix)
                } else {
                    extend_known_section(&store, &source(), head, &expected)
                }
                .unwrap();
                if added == 0 {
                    assert!(store.log.borrow().is_empty());
                }
                receipt(
                    &format!("normal/{n}/{added}/{mode}"),
                    &store,
                    Some(&after),
                    stats,
                    out,
                );
                assert_section(&store, &expected, &after, out);
            }
        }
    }
}
fn byte_cutoffs(stats: &mut Counts, out: &mut impl Write) {
    for limit in [BUDGET - 1, BUDGET, BUDGET + 1] {
        let base = ["b".repeat(limit - 4)];
        let added = ["typed extension".to_owned()];
        let expected = [base.as_slice(), &added].concat();
        for mode in 0..2 {
            let store = RemoteSessionStore::fixture();
            let head = write_transcript(&store, &source(), &base).unwrap();
            let head_value = serde_json::to_value(&head).unwrap();
            assert_eq!(head_value["pages"][0]["bytes"], limit);
            let key = format!("display-data-{}", head.pages[0].hash);
            store.take_trace();
            let after = if mode == 0 {
                append_section(&store, &source(), head, &added)
            } else {
                extend_known_section(&store, &source(), head, &expected)
            }
            .unwrap();
            let read_old = store
                .log
                .borrow()
                .iter()
                .any(|r| *r == Trace::Read(key.clone(), None));
            assert_eq!(
                read_old,
                limit < BUDGET,
                "sealed byte-budget page was reopened"
            );
            receipt(
                &format!("byte-cutoff/{limit}/{mode}"),
                &store,
                Some(&after),
                stats,
                out,
            );
            assert_section(&store, &expected, &after, out);
        }
    }
}
fn validate_orders(stats: &mut Counts, out: &mut impl Write) {
    let base = test_rows(0, PAGE_ROWS + 1);
    let suffix = test_rows(base.len(), 2);
    let expected = [base.as_slice(), &suffix].concat();
    for fault in 0..9 {
        for mode in 0..2 {
            let store = RemoteSessionStore::fixture();
            let head = write_transcript(&store, &source(), &base).unwrap();
            let mut shape = serde_json::to_value(&head).unwrap();
            let tail = format!("display-data-{}", head.pages.last().unwrap().hash);
            let mut using = source();
            let supplied = match (fault, mode) {
                (0, _) => {
                    store.data.borrow_mut().remove(&tail);
                    &expected
                }
                (1, _) => {
                    store
                        .data
                        .borrow_mut()
                        .insert(tail.clone(), json!(["replacement"]));
                    &expected
                }
                (2, _) => {
                    shape["rows"] = json!(2);
                    &expected
                }
                (3, _) => {
                    shape["pages"][1]["hash"] = json!("g".repeat(64));
                    &expected
                }
                (4, _) => {
                    shape["pages"][1]["bytes"] = json!(CAP + 1);
                    &expected
                }
                (5, _) => {
                    using.snapshot = 18;
                    &expected
                }
                (6, _) => {
                    shape["pages"][0]["rows"] = json!(0);
                    &expected
                }
                (7, _) => {
                    // Authentic digest, wrong typed row cardinality.
                    let wrong = json!([base.last().unwrap(), "extra row"]);
                    let key = hash(&wrong).unwrap();
                    shape["pages"][1]["hash"] = json!(&key);
                    store
                        .data
                        .borrow_mut()
                        .insert(format!("display-data-{key}"), wrong);
                    &expected
                }
                (8, _) => &base[..base.len() - 2],
                _ => unreachable!(),
            };
            let section = serde_json::from_value(shape).unwrap();
            store.take_trace();
            let result = if mode == 0 {
                append_section(
                    &store,
                    &using,
                    section,
                    if fault == 8 { &[] } else { &suffix },
                )
            } else {
                extend_known_section(&store, &using, section, supplied)
            };
            let accept = (mode == 1 && [0, 1, 7].contains(&fault)) || (mode == 0 && fault == 8);
            assert_eq!(result.is_some(), accept, "fault={fault} mode={mode}");
            let fetches = store.log.borrow();
            match (fault, mode) {
                (0 | 1, 0) => assert!(*fetches == [Trace::Read(tail, None)]),
                (2 | 3 | 4 | 6 | 8, _) => assert!(fetches.is_empty()),
                (5, _) => assert!(matches!(fetches.last(), Some(Trace::Write(_, 18, _, _)))),
                _ => (),
            }
            drop(fetches);
            receipt(
                &format!("fault/{fault}/{mode}"),
                &store,
                result.as_ref(),
                stats,
                out,
            );
            if let Some(result) = result {
                let wanted = if fault == 8 { &base } else { &expected };
                assert_section(&store, wanted, &result, out);
            }
        }
    }
}
#[derive(Deserialize)]
#[serde(transparent)]
struct MaybeWrite(String);
impl Serialize for MaybeWrite {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        if self.0 == "refused by fixture" {
            Err(serde::ser::Error::custom("cannot encode row"))
        } else {
            s.serialize_str(&self.0)
        }
    }
}
fn encode_errors(stats: &mut Counts, out: &mut impl Write) {
    for mode in 0..2 {
        let store = RemoteSessionStore::fixture();
        let base = [MaybeWrite("valid first row".into())];
        let head = write_transcript(&store, &source(), &base).unwrap();
        let tail = format!("display-data-{}", head.pages[0].hash);
        let suffix = [MaybeWrite("refused by fixture".into())];
        store.take_trace();
        let result = if mode == 0 {
            append_section(&store, &source(), head, &suffix)
        } else {
            extend_known_section(
                &store,
                &source(),
                head,
                &[
                    MaybeWrite("valid first row".into()),
                    MaybeWrite("refused by fixture".into()),
                ],
            )
        };
        assert!(result.is_none());
        if mode == 0 {
            assert!(*store.log.borrow() == [Trace::Read(tail, None)]);
        } else {
            assert!(store.log.borrow().is_empty());
        }
        receipt(&format!("encode-error/{mode}"), &store, None, stats, out);
    }
}
pub fn run() {
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut counts = Counts::default();
    normal(&mut counts, &mut out);
    byte_cutoffs(&mut counts, &mut out);
    validate_orders(&mut counts, &mut out);
    encode_errors(&mut counts, &mut out);
    out.flush().unwrap();
    eprintln!(
        "cases={} refused={} reads={} writes={} packed={}",
        counts.cases, counts.refused, counts.reads, counts.writes, counts.packed
    );
    assert!(counts.packed > 0);
}
