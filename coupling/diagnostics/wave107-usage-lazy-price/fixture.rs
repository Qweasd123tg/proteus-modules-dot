use proteus_extension::{Value, json};
use std::{env, hint::black_box, time::Instant};
#[path = "packages/usage/src/report.rs"]
mod report;

fn project(t: report::Totals) -> Value {
    let _ = report::PRICE_DATE;
    json!({"input":t.input,"output":t.output,"cached":t.cached,"cache_hit":t.cache_hit_rate(),
        "cache_hit_tokens":t.cache_hit_tokens(),"cache_reported":t.cache_reported,
        "requests":t.requests,"reported":t.fully_reported,"raw_cost":t.cost,"formatted_cost":report::money(t.cost),"priced":t.priced})
}

fn cases() -> Vec<Value> {
    let counts = [
        Value::Null,
        json!(0),
        json!(1),
        json!(-1),
        json!(272000),
        json!(272001),
        json!(i64::MAX),
        json!(3.5),
        json!("bad"),
    ];
    let mut rows = Vec::new();
    for model in [
        "",
        "unknown",
        "gpt-6-astra",
        "gpt-5.6",
        "gpt-5.6-sol",
        "gpt-5.6-terra",
        "gpt-5.6-luna",
    ] {
        for (i, input) in counts.iter().enumerate() {
            for (j, output) in counts.iter().enumerate() {
                let cached = &counts[(i + j) % counts.len()];
                let written = &counts[(i * 2 + j * 3) % counts.len()];
                rows.push(json!({"model":{"model":model},"usage":{"input_tokens":input,"output_tokens":output,"cached_input_tokens":cached,"cache_creation_input_tokens":written}}));
            }
        }
    }
    rows
}

fn bench() {
    for model in ["unknown", "gpt-6-astra"] {
        let data = (0..30_000).map(|i| json!({"model":{"model":model},"usage":{"input_tokens":272005 + i,"output_tokens":51,"cached_input_tokens":4096,"cache_creation_input_tokens":12.5}})).collect::<Vec<_>>();
        let start = Instant::now();
        let mut counter = 0;
        for _ in 0..50 {
            let totals = black_box(report::summarize(black_box(&data)));
            counter += totals.requests + totals.priced;
        }
        println!("{model} {counter} {}", start.elapsed().as_micros());
    }
}

fn main() {
    match env::args().nth(1).as_deref() {
        Some("oracle") => {
            let cases = cases();
            for row in &cases {
                println!("{}", project(report::summarize(std::slice::from_ref(row))));
            }
            println!("{}", project(report::summarize(&cases)));
        }
        Some("bench") => bench(),
        _ => panic!("oracle or bench"),
    }
}
