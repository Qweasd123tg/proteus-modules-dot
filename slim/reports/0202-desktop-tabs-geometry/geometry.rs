//! External consumer: compare the tab crate's state and exact f32 bits across builds.
use proteus_tabs::{Edge, Node, PaneId, Size, TabLayout};

const TARGET: PaneId = PaneId(0);
const CHAT: &str = "chat:/synthetic";
type Bounds = (f32, f32, f32);

fn configure(node: &mut Node, slot: usize, mode: usize, level: usize) {
    let Node::Split(split) = node else {
        return;
    };
    assert_eq!(split.children.len(), 3);
    for (i, child) in split.children.iter_mut().enumerate() {
        let fixed = match mode {
            0 => false,               // all weighted
            1 => i != slot,           // last flexible pane takes a lock
            2 => i == slot,           // fixed but not locked
            3 => i == (slot + 1) % 3, // mixed siblings
            _ => unreachable!(),
        };
        let n = (3 * level + i) as f32;
        child.size = if fixed {
            Size::Fixed(107.375 + n * 11.125)
        } else {
            Size::Weight(0.375 + n * 0.625)
        };
        if let Node::Pane(pane) = &mut child.node {
            pane.locked = fixed && i != slot;
            assert_eq!(pane.id == TARGET, i == slot);
        } else {
            assert_eq!(i, slot);
            configure(&mut child.node, slot, mode, level + 1);
        }
    }
}

fn nested(depth: usize, column: bool, slot: usize, mode: usize) -> TabLayout {
    let mut layout = TabLayout::default();
    layout.open(CHAT, |_| false);
    for level in 0..depth {
        let (leading, trailing) = if column ^ (level % 2 == 1) {
            (Edge::Top, Edge::Bottom)
        } else {
            (Edge::Left, Edge::Right)
        };
        for n in 0..2 {
            let id = format!("files:{level}/{n}");
            layout.open_in(&id, TARGET, |_| false);
            layout.split(&id, TARGET, if n < slot { leading } else { trailing });
        }
    }
    layout.activate(TARGET, CHAT);
    configure(&mut layout.root, slot, mode, 0);
    layout.validate().unwrap();
    assert_eq!(layout.pane_count(), 2 * depth + 1);
    assert_eq!(layout.pane_locked(TARGET), Some(false));
    layout
}

fn sizes(node: &Node, out: &mut Vec<(char, u32)>) {
    if let Node::Split(split) = node {
        for child in &split.children {
            out.push(match child.size {
                Size::Fixed(x) => ('f', x.to_bits()),
                Size::Weight(x) => ('w', x.to_bits()),
            });
            sizes(&child.node, out);
        }
    }
}

fn trace(l: &TabLayout, (w, h, gap): Bounds) -> String {
    l.validate().unwrap();
    let raw = serde_json::to_string(l).unwrap();
    let mut lengths = Vec::new();
    sizes(&l.root, &mut lengths);
    let coords: Vec<_> = l
        .rects_spaced(w, h, gap)
        .into_iter()
        .map(|(id, r)| {
            (
                id.0,
                [r.x, r.y, r.w, r.h].map(f32::to_bits),
                l.pane_locked(id),
                l.holds_room(id),
            )
        })
        .collect();
    let closed: Vec<_> = l.closed_ids().collect();
    format!("{raw} {lengths:?} {coords:?} {closed:?}")
}

fn run(source: &TabLayout, depth: usize, (w, h, gap): Bounds) -> String {
    let mut changes = vec![trace(source, (w, h, gap))];
    let mut l = source.clone();
    l.lock_pane(TARGET, true, w, h, gap);
    assert_eq!(l.pane_locked(TARGET), Some(true));
    changes.push(trace(&l, (w, h, gap)));
    let (nw, nh) = (w + 630.125, h + 381.875);
    let before = l.clone();
    l.lock_pane(TARGET, true, nw, nh, gap);
    l.lock_pane(PaneId(u32::MAX), true, nw, nh, gap);
    assert_eq!(l, before);
    changes.push(trace(&l, (nw, nh, gap)));

    let mut unlocked = l.clone();
    unlocked.lock_pane(TARGET, false, nw, nh, gap);
    assert_eq!(unlocked.pane_locked(TARGET), Some(false));
    changes.push(trace(&unlocked, (nw, nh, gap)));
    let mut neighbor = l.clone();
    let peer = neighbor.pane_of(&format!("files:{}/1", depth - 1)).unwrap();
    if neighbor.is_locked(peer) {
        neighbor.lock_pane(peer, false, w, h, gap);
    }
    neighbor.lock_pane(peer, true, nw, nh, gap);
    assert_eq!(neighbor.pane_locked(peer), Some(true));
    changes.push(trace(&neighbor, (nw, nh, gap)));

    for n in 0..2 {
        l.close(&format!("files:{}/{n}", depth - 1));
        changes.push(trace(&l, (w, h, gap)));
    }
    assert!(l.panes().iter().any(|p| l.holds_room(p.id)));
    l.lock_pane(TARGET, false, nw, nh, gap);
    changes.push(trace(&l, (nw, nh, gap)));
    changes.join(" || ")
}

#[test]
fn geometry() {
    let sizes = [
        (1234.125, 711.875, 0.),
        (1001.78125, 779.9375, 1.625),
        (120., 78., 3.5),
        (1., 0., 5.),
    ];
    for depth in [1, 2, 4] {
        for column in [false, true] {
            for slot in 0..3 {
                for mode in 0..4 {
                    let l = nested(depth, column, slot, mode);
                    for (index, bounds) in sizes.into_iter().enumerate() {
                        let output = run(&l, depth, bounds);
                        println!(
                            "d{depth}/column={column}/slot{slot}/m{mode}/b{index}\tnested\t{output}"
                        );
                    }
                }
            }
        }
    }
    let mut l = TabLayout::default();
    l.open(CHAT, |_| false);
    let before = l.clone();
    for target in [TARGET, PaneId(1)] {
        for lock in [true, false] {
            l.lock_pane(target, lock, 100., 0., 1.);
            assert_eq!(l, before);
            println!(
                "single/{target:?}/{lock}\tnoop\t{}",
                trace(&l, (100., 0., 1.))
            );
        }
    }
}
