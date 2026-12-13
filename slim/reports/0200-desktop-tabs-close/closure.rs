//! External, synthetic tab lifecycle checks. No GUI, extensions or user data.
use proteus_tabs::{Edge, PaneId, TabLayout};

const A: &str = "chat:/a";
const B: &str = "codex:b";
const LEFT: &str = "files:left";
const RIGHT: &str = "files:правая.rs";
const OLD: &str = "terminal:old";

fn trace(layout: &TabLayout) -> String {
    layout.validate().unwrap();
    let wire = serde_json::to_string(layout).unwrap();
    let saved: TabLayout = serde_json::from_str(&wire).unwrap();
    saved.validate().unwrap();
    assert_eq!(serde_json::to_string(&saved).unwrap(), wire);
    assert_eq!(saved.closed_ids().count(), 0);
    assert_eq!(layout.display_snapshot().closed_ids().count(), 0);
    // Debug also records the activation and closed stacks that serde skips.
    format!("{wire} | {layout:?}")
}

fn window(edge: Edge, mode: &str, lock: Option<PaneId>, focus: PaneId) -> TabLayout {
    let mut l = TabLayout::default();
    for id in [OLD, A, B, LEFT, "terminal:scratch"] {
        l.open(id, |_| false);
    }
    l.close(OLD);
    l.set_pinned(A, true);
    l.activate(PaneId(0), B);
    l.split("terminal:scratch", PaneId(0), edge);
    assert_eq!(l.focused, PaneId(1));
    match mode {
        "regular" => l.open_in(RIGHT, PaneId(1), |_| false),
        "preview" | "keep" | "pin" | "replace" => {
            if mode == "replace" {
                l.open_preview("files:old-preview", |_| false);
            }
            l.open_preview(RIGHT, |_| false);
            if mode == "keep" {
                l.keep(RIGHT);
            }
            if mode == "pin" {
                l.set_pinned(RIGHT, true);
            }
        }
        _ => unreachable!(),
    }
    l.extract("terminal:scratch");
    assert_eq!(l.preview.is_some(), matches!(mode, "preview" | "replace"));
    assert_eq!(l.pane_of(RIGHT), Some(PaneId(1)));
    assert!(!l.contains("files:old-preview"));
    if let Some(pane) = lock {
        l.lock_pane(pane, true, 1200., 840., 4.);
        assert!(l.is_locked(pane));
    }
    l.focus(focus);
    l.validate().unwrap();
    assert_eq!(l.closed_ids().collect::<Vec<_>>(), [OLD]);
    l
}

fn compare(name: &str, start: &TabLayout, id: &str) {
    let mut closed = start.clone();
    let mut transferred = start.clone();
    let pin = start.is_pinned(id);
    let original = start.pane_of(id);
    let record = original.is_some() && start.preview.as_deref() != Some(id);
    closed.close(id);
    transferred.extract(id);
    assert_eq!(closed.display_snapshot(), transferred.display_snapshot());
    assert_eq!(
        serde_json::to_vec(&closed).unwrap(),
        serde_json::to_vec(&transferred).unwrap()
    );
    assert_eq!(transferred.closed_ids().collect::<Vec<_>>(), [OLD]);
    assert!(!closed.contains(id));
    let before_restore = trace(&closed);
    if record {
        assert_eq!(closed.closed_ids().collect::<Vec<_>>(), [OLD, id]);
        let restore = closed.take_closed(|_| true).unwrap();
        assert_eq!(restore.id, id);
        assert_eq!(closed, transferred);
        let expected = original
            .filter(|&pane| closed.pane(pane).is_some())
            .unwrap_or(closed.focused);
        closed.restore_closed(&restore);
        assert_eq!(closed.pane_of(id), Some(expected));
        assert_eq!(closed.active(expected), Some(id));
        assert_eq!(closed.is_pinned(id), pin);
    } else {
        assert_eq!(closed, transferred);
        if original.is_none() {
            assert_eq!(&closed, start);
        }
    }
    assert_eq!(closed.closed_ids().collect::<Vec<_>>(), [OLD]);
    println!(
        "{name}\tpair\t{before_restore} || {} || {}",
        trace(&transferred),
        trace(&closed)
    );
}

#[test]
fn close_and_extract() {
    for edge in [Edge::Left, Edge::Right, Edge::Top, Edge::Bottom] {
        for lock in [None, Some(PaneId(0)), Some(PaneId(1))] {
            for mode in ["regular", "preview", "keep", "pin", "replace"] {
                for focus in [PaneId(0), PaneId(1)] {
                    let l = window(edge, mode, lock, focus);
                    for id in [A, B, LEFT, RIGHT, "missing"] {
                        compare(&format!("{edge:?}/{lock:?}/{mode}/{focus:?}/{id}"), &l, id);
                    }
                }
            }
        }
    }
    for right in [false, true] {
        let mut l = TabLayout::default();
        for id in ["pin", "left", "anchor", "right"] {
            l.open(id, |_| false);
        }
        l.open_preview("preview", |_| false);
        l.set_pinned("pin", true);
        if right {
            l.close_right("anchor");
            assert_eq!(l.closed_ids().collect::<Vec<_>>(), ["right"]);
        } else {
            l.close_others("anchor");
            assert_eq!(l.closed_ids().collect::<Vec<_>>(), ["left", "right"]);
        }
        assert!(l.is_pinned("pin") && l.preview.is_none());
        assert_eq!(l.active(l.focused), Some("anchor"));
        println!("batch/{right}\tbatch\t{}", trace(&l));
    }
    let mut l = TabLayout::default();
    l.open(A, |_| false);
    l.set_pinned(A, true);
    l.open(B, |_| false);
    l.split(B, PaneId(0), Edge::Right);
    l.focus(PaneId(0));
    l.close_active();
    assert_eq!(l.active(l.focused), Some(B));
    assert!(l.is_pinned(A));
    assert_eq!(l.closed_ids().count(), 0);
    l.close_active();
    assert!(l.is_pinned(A));
    l.close_active();
    assert_eq!(l.closed_ids().collect::<Vec<_>>(), [B]);
    println!("keyboard\tfocus\t{}", trace(&l));
    let mut destination = TabLayout::default();
    destination.open(A, |_| false);
    destination.set_pinned(A, l.is_pinned(A));
    l.extract(A);
    assert_eq!(l.closed_ids().collect::<Vec<_>>(), [B]);
    assert!(l.active_chat(None).is_none() && destination.is_pinned(A));
    println!(
        "last-tab\ttransfer\t{} || {}",
        trace(&l),
        trace(&destination)
    );

    let mut l = TabLayout::default();
    for id in [A, B, A] {
        l.open(id, |_| false);
        l.close(id);
    }
    assert_eq!(l.closed_ids().collect::<Vec<_>>(), [B, A]);
    println!("dedup\treopen\t{}", trace(&l));
    let restore = l.take_closed(|_| true).unwrap();
    l.open_preview(A, |_| false);
    l.restore_closed(&restore);
    assert_eq!(l.preview, None);
    assert_eq!(l.chats().collect::<Vec<_>>(), [A]);
    println!("already-open\treopen\t{}", trace(&l));
    l.close(A);
    assert_eq!(l.take_closed(|id| id != A).unwrap().id, B);
    assert!(l.take_closed(|_| true).is_none());
    println!("unavailable\treopen\t{}", trace(&l));
    let mut l = TabLayout::default();
    for i in 0..1025 {
        let id = format!("files:{i}");
        l.open(&id, |_| false);
        l.close(&id);
    }
    assert_eq!(l.closed_ids().count(), 1024);
    assert_eq!(l.closed_ids().next(), Some("files:1"));
    assert_eq!(l.closed_ids().next_back(), Some("files:1024"));
    for i in (1..=1024).rev() {
        assert_eq!(l.take_closed(|_| true).unwrap().id, format!("files:{i}"));
    }
    assert!(l.take_closed(|_| true).is_none());
    println!("1024-limit\tcap\t{}", trace(&l));
}
