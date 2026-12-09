fn model(key: &str, default_effort: &str, efforts: Vec<String>) -> Model {
    Model {
        id: format!("catalog:{key}"), model: key.into(), title: format!("Title {key}"),
        description: "description".repeat(24), default: true, default_effort: default_effort.into(),
        efforts,
    }
}

#[test]
fn exact_model_action_and_preference_fallback() {
    let key = "request-id";
    let selected_values = [None, Some("else".into()), Some(key.into())];
    let mut rows = 0;
    let mut restore_cases = 0;
    for default in ["", "low", "high", "medium", " unusual "] {
        for mask in 0..32 {
            let values = ["", "low", "high", "medium", " unusual "];
            let efforts: Vec<String> = values.iter().enumerate()
                .filter_map(|(i, value)| ((mask & (1 << i)) != 0).then(|| (*value).into()))
                .collect();
            let m = model(key, default, efforts);
            let allowed_default = values.iter().position(|v| v == &default)
                .filter(|i| (mask & (1 << i)) != 0).map(|i| values[i]);
            for selected in &selected_values {
                let ((title, highlighted), act) = row(&m, selected);
                assert_eq!(title, "Title request-id");
                assert_eq!(highlighted, selected.as_deref() == Some(key));
                for busy in [false, true] {
                    let mut chat = Chat { session: Session(busy),
                        codex: Some(Binding { model: Some("old".into()), effort: Some("previous".into()) }) };
                    let mut cx = Context::default();
                    act(&mut chat, &mut cx);
                    let b = chat.codex.unwrap();
                    if busy {
                        assert_eq!(b.model.as_deref(), Some("old"));
                        assert_eq!(b.effort.as_deref(), Some("previous"));
                    } else {
                        assert_eq!(b.model.as_deref(), Some(key));
                        assert_eq!(b.effort.as_deref(), allowed_default);
                    }
                    assert_eq!(cx.saves, usize::from(!busy));
                    assert_eq!(cx.notifications, usize::from(!busy));
                    rows += 1;
                }
            }

            for effort in [None, Some("low"), Some("high"), Some("unsupported"), Some("")] {
                let mut s = CodexSelections::default();
                s.remember("thread", CodexSelection { model: key.into(), effort: effort.map(str::to_owned) });
                let expected = effort.filter(|saved| values.iter().position(|v| v == saved)
                    .is_some_and(|i| (mask & (1 << i)) != 0)).or(allowed_default);
                for (thread, is_new) in [("thread", false), ("other", true)] {
                    let restored = s.selection(thread, is_new, std::slice::from_ref(&m)).unwrap();
                    assert_eq!(restored.model, key);
                    assert_eq!(restored.effort.as_deref(), expected);
                    restore_cases += 1;
                }
                assert!(s.selection("other", false, std::slice::from_ref(&m)).is_none());
                assert!(s.selection("thread", false, &[]).is_none());
            }
        }
    }
    println!("{rows} menu actions; {restore_cases} positive restores, plus removed/missing negative controls");
}

use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
thread_local! {
    static COUNT: Cell<Option<(usize, usize)>> = const { Cell::new(None) };
}
struct Meter;
#[global_allocator]
static METER: Meter = Meter;
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        COUNT.with(|c| if let Some((n,b)) = c.get() { c.set(Some((n+1,b+l.size()))) });
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) { unsafe { System.dealloc(p,l) } }
}

#[test]
fn owned_model_menu_row_allocations() {
    let m = model("request-id", "medium", vec!["low".into(), "medium".into(), "high".into()]);
    let selected = Some("request-id".to_owned());
    COUNT.with(|c| c.set(Some((0, 0))));
    let row = std::hint::black_box(row(std::hint::black_box(&m), &selected));
    let (allocs, bytes) = COUNT.with(|c| c.replace(None).unwrap());
    assert_eq!(row.0, ("Title request-id".to_owned(),true));
    println!("row allocs={allocs} bytes={bytes}");
}
