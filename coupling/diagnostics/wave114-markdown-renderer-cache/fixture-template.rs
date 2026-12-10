use super::*;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};
struct Alloc;
static TRACK: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
fn record(bytes: usize) {
    if TRACK.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(bytes, Relaxed);
    }
}
unsafe impl GlobalAlloc for Alloc {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(size);
        unsafe { System.realloc(p, layout, size) }
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p, layout) }
    }
}
#[global_allocator]
static ALLOCATOR: Alloc = Alloc;
fn projection(
    doc: &mut Markdown,
    source: &str,
    values: &proteus_extension::Value,
) -> proteus_extension::ui::SharedColumn {
    let names = values
        .get("languages")
        .and_then(|value| value.as_array())
        .into_iter()
        .flatten()
        .filter_map(|value| value.as_str());
    let languages = COLLECT_LANGUAGES;
    doc.document_root("fixture", source, PASS_LANGUAGES).unwrap()
}
fn count<T>(label: &str, f: impl FnOnce() -> T) -> T {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    TRACK.store(true, Relaxed);
    let result = black_box(f());
    TRACK.store(false, Relaxed);
    println!("WORK {label} {} {}", CALLS.load(Relaxed), BYTES.load(Relaxed));
    result
}
#[test]
fn renderer_map_parity() {
    use proteus_extension::json;
    let languages = [
        json!({}),
        json!({"languages":42}),
        json!({"languages":[]}),
        json!({"languages":[false,42,[],{}]}),
        json!({"languages":[null,"latex",17,"mermaid","md","json-render","svg"]}),
        json!({"languages":["tex","markdown","json-render",null,"svg","tex","mermaid"]}),
        json!({"languages":["latex","tex","markdown","mermaid","svg",false]}),
        json!({"languages":["mermaid","tex","latex","md"]}),
        json!({"languages":["Математика","", "latex","LaTeX","mermaid",false]}),
    ];
    let sources=[
        "Обычный текст café.", "Обычный текст café. **Новый**", "Обычный текст café. **Новый**",
        "Price $100 and $x^2$.", "Price $100 and $x^2$.",
        "Intro\n\n```mermaid\ngraph TD;\n```\n\n\nOutro.",
        "Intro\n\n```mermaid\ngraph TD;\n```\n\n\nOutro. \n",
        "Intro\n\n```mermaid\ngraph TD;\n```\n\n\nOutro. \n",
        "\u{feff}Привет\r\n\r\n$$\r\nx^2\r\n$$\r\n",
        "```md\nMarkdown sample with $x$.\n```",
        "Intro [first][a]\n\n[a]: https://example.invalid/",
    ];
    let mut outcomes=0;
    for start in 0..languages.len() {
        let mut live=Markdown::default();
        for end in 0..languages.len() {
            for source in sources {
                let policy=&languages[(start+end)%languages.len()];
                let warm=projection(&mut live,source,policy);
                let cold=projection(&mut Markdown::default(),source,policy);
                let warm=serde_json::to_string(&warm).unwrap();
                let cold=serde_json::to_string(&cold).unwrap();
                assert_eq!(cold,warm);
                println!("WIRE {warm}");
                outcomes+=1;
            }
        }
    }
    println!("DIFF {outcomes} warm/cold outputs");
}
#[test]
fn allocation_cases() {
    use proteus_extension::json;
    let langs=json!({"languages":[false,"md","markdown","tex","latex","mermaid","json-render","svg"]});
    let no_langs=json!({"languages":[false,123,{}]});
    let mut doc=Markdown::default();
    let same="Привет **мир**."; let edited="Привет **мир** и продолжение.";
    let _=projection(&mut doc,same,&langs);
    let _=count("same with languages", ||projection(&mut doc,black_box(same),black_box(&langs)));
    let _=count("edited with languages", ||projection(&mut doc,black_box(edited),black_box(&langs)));
    let _=count("same after edited with languages", ||projection(&mut doc,black_box(edited),black_box(&langs)));
    let _=projection(&mut doc,same,&no_langs);
    let _=count("same without languages", ||projection(&mut doc,black_box(same),black_box(&no_langs)));
}
