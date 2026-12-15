use proteus_extension::{Extension, Host, Map, Result, Surface, Value, ValueExt, json, run, ui};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};

struct Meter;
static WATCH: AtomicBool = AtomicBool::new(false);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static HIGH: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);

fn add(bytes: usize) {
    HIGH.fetch_max(LIVE.fetch_add(bytes, Relaxed) + bytes, Relaxed);
    CALLS.fetch_add(1, Relaxed);
}

unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let out = unsafe { System.alloc(layout) };
        if !out.is_null() && WATCH.load(Relaxed) {
            add(layout.size());
        }
        out
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        if WATCH.load(Relaxed) {
            LIVE.fetch_sub(layout.size(), Relaxed);
        }
        unsafe { System.dealloc(ptr, layout) };
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new: usize) -> *mut u8 {
        let out = unsafe { System.realloc(ptr, layout, new) };
        if !out.is_null() && WATCH.load(Relaxed) {
            LIVE.fetch_sub(layout.size(), Relaxed);
            add(new);
        }
        out
    }
}

#[global_allocator]
static ALLOC: Meter = Meter;

#[derive(Default)]
struct Demo;

impl Extension for Demo {
    fn render(
        &mut self,
        host: &mut Host,
        view: &str,
        _: Surface,
        argument: Option<&str>,
    ) -> Result {
        let frame: Value = serde_json::from_str(argument.unwrap_or("{}"))?;
        let options = frame
            .list("choices")
            .iter()
            .map(|row| {
                let key = row.at("value");
                (key.clone(), row.str("label").to_owned())
            })
            .collect::<Vec<_>>();
        let selected = frame.at("selected");
        let shown = ui::select(
            frame.str("id"),
            frame.str("title"),
            &options,
            selected,
            frame.str("action"),
        );
        let owned = ui::select_owned(
            frame.str("id"),
            frame.str("title"),
            options,
            selected,
            frame.str("action"),
        );
        // Verify alignment without depending on JSON object equivalence ignoring order.
        assert_eq!(shown.to_string(), owned.to_string());
        host.show(view, shown);
        Ok(())
    }
}

fn allocations() {
    let measure = |path: &str,
                   form: fn(&[(Value, String)], &Value) -> Value,
                   rows: &[(Value, String)],
                   selected: &Value| {
        LIVE.store(0, Relaxed);
        HIGH.store(0, Relaxed);
        CALLS.store(0, Relaxed);
        WATCH.store(true, Relaxed);
        let widget = std::hint::black_box(form(rows, selected));
        WATCH.store(false, Relaxed);
        println!(
            "{path} {} {} {} {}",
            rows.len(),
            CALLS.load(Relaxed),
            HIGH.load(Relaxed),
            LIVE.load(Relaxed)
        );
        widget
    };
    fn borrowed(rows: &[(Value, String)], selected: &Value) -> Value {
        ui::select("test", "Test", rows, selected, "choose")
    }
    fn cloned(rows: &[(Value, String)], selected: &Value) -> Value {
        ui::select_owned("test", "Test", rows.iter().cloned(), selected, "choose")
    }
    for (fill, capacity) in [(0, 0), (1, 1), (6, 6), (128, 128), (1, 32768), (6, 32768)] {
        let mut map = Map::with_capacity(capacity);
        for n in 0..fill {
            map.insert(
                format!("键{n:04}"),
                json!([true, n, "д 🧬", {"b":3,"a":-0.0}]),
            );
        }
        let key = Value::Object(map);
        let rows = [(key, "×".repeat(9)), (json!(""), String::new())];
        println!("case {fill} {capacity}");
        let baseline = measure("borrowed", borrowed, &rows, &rows[0].0);
        let alternative = measure("clone", cloned, &rows, &rows[0].0);
        assert_eq!(baseline.to_string(), alternative.to_string());
    }
}

fn main() {
    if std::env::args().nth(1).as_deref() == Some("alloc") {
        allocations();
    } else {
        run(Demo);
    }
}
