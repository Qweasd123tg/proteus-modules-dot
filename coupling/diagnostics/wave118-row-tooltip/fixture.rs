use gpui_kit::SharedString;
use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell, hint::black_box};

struct Row {
    label: String,
    detail: String,
    meta: Vec<String>,
    hint: Option<String>,
    hint_detail: Option<String>,
}
include!("exact.rs");

// Counts allocator requests made by just the selected stage, per thread, not process memory.
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
struct Counts(usize, usize);
thread_local! { static ACTIVE: Cell<Option<Counts>> = const { Cell::new(None) }; }
struct Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        ACTIVE.with(|c| if let Some(Counts(n, bytes)) = c.get() {c.set(Some(Counts(n+1, bytes+layout.size())));});
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, old: Layout, size: usize) -> *mut u8 {
        ACTIVE.with(|c| if let Some(Counts(n, bytes)) = c.get() {c.set(Some(Counts(n+1, bytes+size)));});
        unsafe { System.realloc(ptr, old, size) }
    }
}
#[global_allocator] static GLOBAL: Counter = Counter;

fn sample<T>(f: impl FnOnce() -> T) -> (T, Counts) {
    ACTIVE.set(Some(Counts::default()));
    let value = black_box(f());
    let counts = ACTIVE.replace(None).unwrap();
    (value, counts)
}

fn text_content<T: Clone + Into<SharedString>>(parts: &(Option<T>, Option<T>)) -> [Option<SharedString>; 2] {
    // Same clone and String-to-SharedString conversion as attaching child text.
    [parts.0.clone().map(Into::into), parts.1.clone().map(Into::into)]
}

#[test]
fn projection_preserves_text_and_duplicate_rules() {
    let text = ["", " ", "    ", "\u{a0}", " \\x ", "строка", " строка", "строка\u{a0}", "🚀", " 🚀 ", "\nabc\r", "Abc", "\nabc\nстрока"];
    let mut scenarios = 0;
    for label in text {
        for detail in text {
            for meta in [vec![], vec![label.into(), detail.into()], vec![" ".into(), "строка".into(), " Абв\u{a0}".into()]] {
                for hint in std::iter::once(None).chain(text.iter().map(|value| Some((*value).to_owned()))) {
                    for hint_detail in std::iter::once(None).chain(text.iter().map(|value| Some((*value).to_owned()))) {
                        let row = Row { label: label.into(), detail: detail.into(), meta: meta.clone(), hint: hint.clone(), hint_detail};
                        assert_eq!(before::tree(&row), after::tree(&row));
                        let expected = text_content(&before::list(&row));
                        assert_eq!(expected, text_content(&after::list(&row)));
                        scenarios += 1;
                    }
                }
            }
        }
    }
    assert_eq!(scenarios, 99_372);
    println!("{scenarios} parity scenarios for both row types");
}

#[test]
fn allocations_for_discarded_and_shown_text() {
    let label = "Ж".repeat(2048);
    let note = "⚙".repeat(2048);
    let row = Row {
        label: label.clone(), detail: note.clone(), meta: vec![note.clone()],
        hint: Some(label), hint_detail: Some(note),
    };
    let (old, cb) = sample(|| (before::list(black_box(&row)), before::tree(black_box(&row))));
    let (new, ca) = sample(|| (after::list(black_box(&row)), after::tree(black_box(&row))));
    assert!(old.0.0.is_none() && old.0.1.is_none() && old.1.is_none());
    assert!(new.0.0.is_none() && new.0.1.is_none() && new.1.is_none());
    assert_eq!((cb, ca), (Counts(3, 14336), Counts(0, 0)));
    println!("duplicated list + tree hint preparation: {cb:?} -> {ca:?}");

    for value in ["мал".into(), "непоказанный, исходный отступ  ".repeat(256)] {
        let visible = Row { hint: Some(value.clone()), hint_detail: Some(format!(" {value}")), ..Row {
            label: "L".into(), detail: "other".into(), meta: vec![], hint: None, hint_detail: None
        }};
        let ((lb, tb), pb) = sample(|| (before::list(black_box(&visible)), before::tree(black_box(&visible))));
        let ((la, ta), pa) = sample(|| (after::list(black_box(&visible)), after::tree(black_box(&visible))));
        let (bodies_b, hb) = sample(|| text_content(black_box(&lb)));
        let (bodies_a, ha) = sample(|| text_content(black_box(&la)));
        assert_eq!((tb, bodies_b), (ta, bodies_a));
        assert!(pa.0 < pb.0);
        assert!(pa.1 < pb.1);
        assert!(hb.0 > ha.0 && hb.1 > ha.1);
        assert_eq!(ha, Counts::default());
        println!("visible, {} bytes: prepare {pb:?} -> {pa:?}; list body text {hb:?} -> {ha:?}", value.len());
    }
}
