use proteus_extension::{Value, json, ui};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    env,
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

struct Counter;
static ALLOCATIONS: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        ALLOCATIONS.fetch_add(1, Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        ALLOCATIONS.fetch_add(1, Relaxed);
        unsafe { System.realloc(ptr, layout, size) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}
#[global_allocator]
static ALLOCATOR: Counter = Counter;

type Wrap = fn(Vec<Value>) -> Value;
const VARIANTS: [(&str, &str, Wrap); 3] = [
    ("panel_editor", "children", ui::panel_editor),
    ("sortable", "items", |items| {
        ui::sortable("selectors", items, "переместить")
    }),
    ("sortable_item", "children", |children| {
        ui::sortable_item("branch", "Порядок", children)
    }),
];

fn controls(count: usize, capacity: usize, padding: usize) -> Vec<Value> {
    let mut nodes = Vec::with_capacity(capacity);
    for i in 0..count {
        let label = format!("Строка {i} 🧪\n snow 雪 \"{}\\", ".a".repeat(padding));
        let group = ui::row(vec![
            ui::text(label),
            ui::input("choice", "Draft", "—", "change"),
            ui::progress(-0.0, f64::INFINITY),
        ]);
        let metadata = json!({"z": [null, {"action": "ordinary change", "value": ["雪", false, -0.0, u64::MAX]}, true], "a": ["other", 1]});
        nodes.push(ui::Node::with(group, "metadata", metadata));
    }
    nodes
}

fn main() {
    match env::args().nth(1).as_deref() {
        Some("oracle") => {
            for count in [0, 1, 2, 5, 13] {
                for reserve in [0, 12] {
                    for padding in [0, 1, 52] {
                        for (_, _, wrap) in VARIANTS {
                            let nodes = controls(count, count + reserve, padding);
                            println!("{}", wrap(nodes));
                        }
                    }
                }
            }
        }
        Some("allocations") => {
            let moved = match env::args().nth(2).as_deref() {
                Some("before") => false,
                Some("after") => true,
                _ => panic!("allocations before|after"),
            };
            for (name, key, wrap) in VARIANTS {
                let nodes = controls(128, 128, 64);
                let vector = nodes.as_ptr();
                let nested = nodes[0]["children"][0]["text"].as_str().unwrap().as_ptr();
                let before = ALLOCATIONS.load(Relaxed);
                let result = black_box(wrap(black_box(nodes)));
                let count = ALLOCATIONS.load(Relaxed) - before;
                let owned = result[key].as_array().unwrap();
                assert_eq!(owned.len(), 128);
                assert_eq!(owned[0]["children"][1]["action"], "change");
                let same_vector = vector == owned.as_ptr();
                let same_nested =
                    nested == owned[0]["children"][0]["text"].as_str().unwrap().as_ptr();
                assert_eq!(same_vector, moved, "{name}: vector ownership");
                assert_eq!(same_nested, moved, "{name}: nested string ownership");
                if moved {
                    assert!(
                        count < 20,
                        "{name}: no allocation proportional to children: {count}"
                    );
                } else {
                    assert!(count > 128, "{name}: baseline is a deep copy: {count}");
                }
                println!(
                    "{name}: allocations={count} same_vector={same_vector} same_nested={same_nested}"
                );
            }
        }
        _ => panic!("oracle/allocations"),
    }
}
