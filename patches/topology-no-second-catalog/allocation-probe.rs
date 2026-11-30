// Compiles the two exact topology projection functions against inert data shapes.
use std::{
    alloc::{GlobalAlloc, Layout, System},
    collections::BTreeMap,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};

static TRACK: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);

struct Meter;
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        if TRACK.load(Relaxed) {
            CALLS.fetch_add(1, Relaxed);
            BYTES.fetch_add(layout.size(), Relaxed);
        }
        unsafe { System.alloc(layout) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}

#[global_allocator]
static ALLOC: Meter = Meter;

mod core {
    #[derive(Clone, Copy)]
    #[allow(dead_code)]
    pub enum AssemblyModuleSource { Builtin, Process, Config, Unknown }
    pub struct Manifest {
        pub version: String,
        pub api_version: String,
        pub capabilities: Vec<String>,
        pub description: Option<String>,
    }
    pub struct ModuleCatalogEntrySummary {
        pub id: String,
        pub slot: String,
        pub manifest: Manifest,
    }
    pub fn catalog_module_source(_: &ModuleCatalogEntrySummary) -> AssemblyModuleSource {
        AssemblyModuleSource::Process
    }
}
#[derive(Debug, PartialEq, Eq)]
enum ModuleSourceTopology { Builtin, Process, Config, Unknown }
#[derive(Debug, PartialEq, Eq)]
struct ModuleTopology {
    id: String, slot: String, active: bool, source: ModuleSourceTopology,
    version: String, api_version: String, capabilities: Vec<String>, description: Option<String>,
}

mod before { include!(env!("BEFORE_MODULES_RS")); }
mod after { include!(env!("AFTER_MODULES_RS")); }

fn measured<T>(project: impl FnOnce() -> T) -> (T, usize, usize) {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    TRACK.store(true, Relaxed);
    let value = std::hint::black_box(project());
    TRACK.store(false, Relaxed);
    (value, CALLS.load(Relaxed), BYTES.load(Relaxed))
}

fn main() {
    for entries in [100, 1000, 5000] {
        let catalog = (0..entries).map(|n| core::ModuleCatalogEntrySummary {
            id: format!("module-{n:04}"),
            slot: format!("slot-{}", n % 8),
            manifest: core::Manifest {
                version: "0.1.0".into(), api_version: "v5".into(),
                capabilities: vec!["process".into()], description: None,
            },
        }).collect::<Vec<_>>();
        let mut selected = catalog[..8].iter()
            .map(|entry| (entry.slot.clone(), entry.id.clone())).collect::<BTreeMap<_, _>>();
        selected.insert("slot-3".into(), "missing".into());
        let (a, ac, ab) = measured(|| before::build_modules(&catalog, &selected));
        let (b, bc, bb) = measured(|| after::build_modules(&catalog, &selected));
        assert_eq!(a, b);
        println!("{entries},{ac},{bc},{ab},{bb}");
    }
}
