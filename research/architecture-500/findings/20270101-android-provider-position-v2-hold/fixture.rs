#![forbid(unsafe_code)]
// Source-linked d628 PickerNav V2 microfixture; original true locate body retained.
/// A separate editor snapshot, never a fallback list of selectable routes.
/// Names here are display names. Edits carry no paths, credentials or config.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PickerCatalog {
    pub revision: String,
    pub providers: Vec<PickerProvider>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PickerProvider {
    pub name: String,
    pub models: Vec<PickerModel>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PickerModel {
    pub id: String,
    pub visible: bool,
    pub efforts: Vec<PickerEffort>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PickerEffort {
    pub name: String,
    pub visible: bool,
}


mod old {
use super::PickerCatalog;
/// Anchor the open multi-select to both names. When the tab goes away the
/// *list* falls back to the first provider, but not an edit or an open menu.
#[derive(Clone, Default, PartialEq, Eq)]
pub(crate) struct PickerNav {
    pub(crate) provider: Option<String>,
    pub(crate) model: Option<String>,
}

impl PickerNav {
    pub(crate) fn selected(&self, catalog: &PickerCatalog) -> Option<usize> {
        self.locate(catalog)
            .0
            .or_else(|| (!catalog.providers.is_empty()).then_some(0))
    }

    pub(crate) fn locate(&self, catalog: &PickerCatalog) -> (Option<usize>, Option<usize>) {
        let provider = self
            .provider
            .as_ref()
            .and_then(|name| catalog.providers.iter().position(|p| p.name == *name));
        let model = provider.and_then(|p| {
            let id = self.model.as_ref()?;
            catalog.providers[p].models.iter().position(|m| m.id == *id)
        });
        (provider, model)
    }
}

}
mod new {
use super::PickerCatalog;
/// Anchor the open multi-select to both names. When the tab goes away the
/// *list* falls back to the first provider, but not an edit or an open menu.
#[derive(Clone, Default, PartialEq, Eq)]
pub(crate) struct PickerNav {
    pub(crate) provider: Option<String>,
    pub(crate) model: Option<String>,
}

impl PickerNav {
    // The list needs only the provider, not the effort menu's remembered model.
    pub(crate) fn selected(&self, catalog: &PickerCatalog) -> Option<usize> {
        self.provider
            .as_ref()
            .and_then(|name| catalog.providers.iter().position(|p| p.name == *name))
            .or_else(|| (!catalog.providers.is_empty()).then_some(0))
    }

    pub(crate) fn locate(&self, catalog: &PickerCatalog) -> (Option<usize>, Option<usize>) {
        let provider = self
            .provider
            .as_ref()
            .and_then(|name| catalog.providers.iter().position(|p| p.name == *name));
        let model = provider.and_then(|p| {
            let id = self.model.as_ref()?;
            catalog.providers[p].models.iter().position(|m| m.id == *id)
        });
        (provider, model)
    }
}

}

// Harness only. The DTO fields above are exact wire.rs structs, with serde-only
// derives removed so this DCE probe needs no Cargo or external dependencies.
// No product methods are changed or marked inline(never) by the harness.
use std::{hint::black_box, time::Instant};

#[derive(Clone, Copy)]
enum Anchor { NoProvider, NoModel, First, Last, Missing, StaleProvider }

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    providers: usize,
    models: usize,
    id_bytes: usize,
    anchor: Anchor,
}
const CASES: &[Case] = &[
    Case { name: "empty", providers: 0, models: 0, id_bytes: 12, anchor: Anchor::NoProvider },
    Case { name: "one-none", providers: 1, models: 1, id_bytes: 12, anchor: Anchor::NoModel },
    Case { name: "one-first", providers: 1, models: 1, id_bytes: 12, anchor: Anchor::First },
    Case { name: "one-missing", providers: 1, models: 1, id_bytes: 12, anchor: Anchor::Missing },
    Case { name: "ten-last", providers: 1, models: 10, id_bytes: 12, anchor: Anchor::Last },
    Case { name: "ten-stale-provider", providers: 1, models: 10, id_bytes: 12, anchor: Anchor::StaleProvider },
    Case { name: "many-providers", providers: 64, models: 4, id_bytes: 12, anchor: Anchor::Last },
    Case { name: "wide-short-first", providers: 1, models: 8193, id_bytes: 12, anchor: Anchor::First },
    Case { name: "wide-short-last", providers: 1, models: 8193, id_bytes: 12, anchor: Anchor::Last },
    Case { name: "wide160-none", providers: 1, models: 8193, id_bytes: 160, anchor: Anchor::NoModel },
    Case { name: "wide160-last", providers: 1, models: 8193, id_bytes: 160, anchor: Anchor::Last },
    Case { name: "wide160-missing", providers: 1, models: 8193, id_bytes: 160, anchor: Anchor::Missing },
    Case { name: "wide240-first", providers: 1, models: 8193, id_bytes: 240, anchor: Anchor::First },
    Case { name: "wide240-last", providers: 1, models: 8193, id_bytes: 240, anchor: Anchor::Last },
    Case { name: "wide240-missing", providers: 1, models: 8193, id_bytes: 240, anchor: Anchor::Missing },
    Case { name: "wide640-last", providers: 1, models: 4096, id_bytes: 640, anchor: Anchor::Last },
];

type Location = (Option<usize>, Option<usize>);
struct Input {
    catalog: PickerCatalog,
    a: old::PickerNav,
    b: new::PickerNav,
    selected: Option<usize>,
    located: Location,
}
fn model_id(prefix: &str, n: usize) -> String {
    format!("{prefix}-v{n:05}")
}
fn input(case: Case) -> Input {
    let prefix = "z".repeat(case.id_bytes - 7);
    let mut catalog = PickerCatalog { revision: "a".repeat(64), providers: Vec::new() };
    for p in 0..case.providers {
        let name = format!("p{p:03}");
        let models = (0..case.models).rev().map(|n| PickerModel {
            id: model_id(&prefix, n), visible: true,
            efforts: vec![PickerEffort { name: "low".into(), visible: true }],
        }).collect();
        catalog.providers.push(PickerProvider { name, models });
    }
    let p = case.providers.checked_sub(1);
    let model = match case.anchor {
        Anchor::NoProvider | Anchor::NoModel => None,
        Anchor::First => Some(model_id(&prefix, case.models - 1)),
        Anchor::Last | Anchor::StaleProvider => Some(model_id(&prefix, 0)),
        Anchor::Missing => Some(model_id(&prefix, 99999)),
    };
    let provider = match case.anchor {
        Anchor::NoProvider => None,
        Anchor::StaleProvider => Some("not-offered".to_owned()),
        _ => p.map(|p| catalog.providers[p].name.clone()),
    };
    let actual_provider = match case.anchor {
        Anchor::NoProvider | Anchor::StaleProvider => None,
        _ => p,
    };
    let actual_model = match case.anchor {
        Anchor::First => actual_provider.map(|_| 0),
        Anchor::Last => actual_provider.map(|_| case.models - 1),
        _ => None,
    };
    let selected = actual_provider.or_else(|| (!catalog.providers.is_empty()).then_some(0));
    let located = (actual_provider, actual_model);
    let a = old::PickerNav { provider: provider.clone(), model: model.clone() };
    let b = new::PickerNav { provider, model };
    Input { catalog, a, b, selected, located }
}

// Keep externally inspectable *harness* entry points. The exact production
// PickerNav methods themselves have no inlining attributes added.
#[inline(never)]
fn old_selected_code(a: &old::PickerNav, c: &PickerCatalog) -> Option<usize> {
    a.selected(c)
}
#[inline(never)]
fn new_selected_code(b: &new::PickerNav, c: &PickerCatalog) -> Option<usize> {
    b.selected(c)
}
#[inline(never)]
fn old_locate_code(a: &old::PickerNav, c: &PickerCatalog) -> Location {
    a.locate(c)
}
#[inline(never)]
fn new_locate_code(b: &new::PickerNav, c: &PickerCatalog) -> Location {
    b.locate(c)
}
fn verify(x: &Input) {
    let a = black_box(&x.a); let b = black_box(&x.b); let c = black_box(&x.catalog);
    assert_eq!(old_selected_code(a,c), x.selected);
    assert_eq!(new_selected_code(b,c), x.selected);
    assert_eq!(old_locate_code(a,c), x.located);
    assert_eq!(new_locate_code(b,c), x.located);
}
fn duplicate_receiver_shape() {
    let model = || PickerModel { id: "same".into(), visible: true, efforts: Vec::new() };
    let mut c = PickerCatalog { revision: "a".repeat(64), providers: vec![
        PickerProvider { name: "other".into(), models: Vec::new() },
        PickerProvider { name: "p".into(), models: vec![model(), model()] },
        PickerProvider { name: "p".into(), models: vec![PickerModel { id:"later-only".into(), visible:true, efforts:Vec::new() }] },
    ] };
    for (id, located) in [("same",(Some(1),Some(0))), ("later-only",(Some(1),None))] {
        let a=old::PickerNav {provider:Some("p".into()),model:Some(id.into())};
        let b=new::PickerNav {provider:Some("p".into()),model:Some(id.into())};
        assert_eq!(old_selected_code(&a,&c), Some(1));
        assert_eq!(new_selected_code(&b,&c), Some(1));
        assert_eq!(old_locate_code(&a,&c), located);
        assert_eq!(new_locate_code(&b,&c), located);
    }
    c.providers.clear();
    assert_eq!(old_selected_code(&old::PickerNav::default(), &c), None);
    assert_eq!(new_selected_code(&new::PickerNav::default(), &c), None);
}
fn parity() {
    for &case in CASES {
        let x=input(case);
        verify(&x);
        println!("PARITY,{},providers={},models={},id_bytes={},selected={:?},located={:?}",
                 case.name,case.providers,case.models,case.id_bytes,x.selected,x.located);
    }
    duplicate_receiver_shape();
    println!("PARITY,receiver-duplicate-and-empty,ok");
}

fn fold_option(v:Option<usize>) -> usize { v.map_or(0, |i| i.wrapping_add(1)) }
fn fold_location((p,m):Location) -> usize {
    fold_option(p).wrapping_mul(65537).wrapping_add(fold_option(m))
}
// Direct method calls inside loops, not call through the no-inline code probes.
// Optimizer is free to inline selected/locate exactly as in the product crate.
// Per-iteration black_box prevents loop-hoisting; both arms have identical controls.
macro_rules! batch {
    ($name:ident,$nav:path,$method:ident,$fold:ident) => {
        #[inline(never)]
        fn $name(n:&$nav,c:&PickerCatalog,iters:usize)->usize {
            let mut sum=0usize;
            for _ in 0..iters {
                let answer=black_box(black_box(n).$method(black_box(c)));
                sum=sum.wrapping_add($fold(answer));
            }
            black_box(sum)
        }
    }
}
batch!(old_selected_batch,old::PickerNav,selected,fold_option);
batch!(new_selected_batch,new::PickerNav,selected,fold_option);
batch!(old_locate_batch,old::PickerNav,locate,fold_location);
batch!(new_locate_batch,new::PickerNav,locate,fold_location);
fn cpu_ns()->u64 {
    std::fs::read_to_string("/proc/thread-self/schedstat").expect("Linux schedstat")
        .split_whitespace().next().expect("schedstat CPU column").parse().expect("CPU nanoseconds")
}
fn bench(case:Case,operation:&str,variant:&str,iters:usize) {
    assert!(iters>0);
    let x=input(case);
    verify(&x);
    // Fresh case per process; construction, parity and proc reads are outside t.
    let cpu0=cpu_ns();
    let t=Instant::now();
    let checksum=match (operation,variant) {
        ("selected","old")=>old_selected_batch(&x.a,&x.catalog,iters),
        ("selected","new")=>new_selected_batch(&x.b,&x.catalog,iters),
        ("locate","old")=>old_locate_batch(&x.a,&x.catalog,iters),
        ("locate","new")=>new_locate_batch(&x.b,&x.catalog,iters),
        _=>panic!("bad operation/variant"),
    };
    let wall=t.elapsed().as_nanos();
    let cpu=cpu_ns().checked_sub(cpu0).expect("monotonic schedstat");
    let expected=match operation {
        "selected"=>fold_option(x.selected),
        "locate"=>fold_location(x.located),
        _=>unreachable!(),
    }.wrapping_mul(iters);
    assert_eq!(checksum,expected);
    println!("BENCH,{},{},{},{},{},{},{}",case.name,operation,variant,iters,cpu,wall,checksum);
}
fn main() {
    let args:Vec<String>=std::env::args().collect();
    match args.as_slice() {
        [_,mode] if mode=="parity"=>parity(),
        [_,mode,case,op,variant,iters] if mode=="bench"=>{
            let case=*CASES.iter().find(|c|c.name==case.as_str()).expect("case");
            bench(case,op,variant,iters.parse().expect("iterations"));
        }
        _=>panic!("usage: fixture parity | fixture bench CASE selected|locate old|new ITERATIONS"),
    }
}
