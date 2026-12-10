from pathlib import Path
for scenario in ("before", "after", "stack-before", "stack-after"):
    source = Path(scenario, "packages/usage/src/report.rs").read_text()
    dest = Path(scenario, "probed")
    dest.mkdir(exist_ok=True)
    Path(dest, "main.rs").write_text(Path(scenario,"packages/usage/src/main.rs").read_text())
    start = '        let count = |field| usage.i64(field).filter(|count| *count >= 0);'
    replacement = '''
        let count = |field| {
            if field == "cache_creation_input_tokens" {
                PRICE_COUNTER.with(|n| n.set(n.get() + 1));
            }
            usage.i64(field).filter(|count| *count >= 0)
        };'''
    assert source.count(start) == 1
    count_probe = """
thread_local! { static PRICE_COUNTER: std::cell::Cell<usize> = const { std::cell::Cell::new(0) }; }
#[test]
fn synthetic_report_liveness_and_count() {
    use proteus_extension::json;

    let expect_lazy = std::env::var("EXPECT_LAZY").unwrap() == "1";
    for (name, stride) in [("unknown_only", usize::MAX), ("mixed", 4), ("known_only", 1)] {
        let records = (0..4096).map(|i| {
            let model = if stride != usize::MAX && i % stride == 0 { "gpt-6-astra" } else { "no-tariff" };
            json!({"model":{"model":model},"usage":{
                "input_tokens":4096,"output_tokens":2,"cached_input_tokens":256,"cache_creation_input_tokens":16.5
            }})
        }).collect::<Vec<_>>();
        PRICE_COUNTER.with(|n| n.set(0));
        let totals = summarize(&records);
        let probes = PRICE_COUNTER.with(|n| n.get());
        let priced = if stride == usize::MAX {0} else {4096 / stride};
        assert_eq!(totals.requests,4096);
        assert_eq!(totals.fully_reported,4096);
        assert_eq!(totals.priced,priced);
        assert_eq!(totals.cache_reported,4096);
        assert_eq!(totals.cached,Some(4096*256));
        assert_eq!(probes, if expect_lazy {priced} else {4096}, "{name}: price-only lookup count");
        let view = crate::summary(&json!({"requests":records}));
        println!("count:{name}:{probes}");
        println!("wire:{name}:{}", serde_ndjson(view));
    }
}
fn serde_ndjson(view: Vec<proteus_extension::Value>) -> String {
    proteus_extension::Value::Array(view).to_string()
}
"""
    Path(dest, "report.rs").write_text(source.replace(start,replacement) + count_probe)
