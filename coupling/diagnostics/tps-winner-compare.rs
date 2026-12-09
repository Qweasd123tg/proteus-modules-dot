#[path = "originals/before.rs"]
mod a;
#[path = "originals/after.rs"]
mod b;

use proteus_extension::{Value, json};

fn take_a(
    value: Value,
    selected: Option<(&str, &str)>,
) -> Result<Option<(String, String, u64, u64, String)>, &'static str> {
    let selected = selected.map(|(provider, name)| a::Model {
        provider: provider.into(),
        name: name.into(),
    });
    let sample = a::latest(value, selected.as_ref())?;
    Ok(sample.map(|sample| {
        let shown = a::decimal(sample.rate());
        (
            sample.model.provider,
            sample.model.name,
            sample.output,
            sample.elapsed_ms,
            shown,
        )
    }))
}

fn take_b(
    value: Value,
    selected: Option<(&str, &str)>,
) -> Result<Option<(String, String, u64, u64, String)>, &'static str> {
    let selected = selected.map(|(provider, name)| b::Model {
        provider: provider.into(),
        name: name.into(),
    });
    let sample = b::latest(value, selected.as_ref())?;
    Ok(sample.map(|sample| {
        let shown = b::decimal(sample.rate());
        (
            sample.model.provider,
            sample.model.name,
            sample.output,
            sample.elapsed_ms,
            shown,
        )
    }))
}

fn next(seed: &mut u64, bound: usize) -> usize {
    *seed = seed
        .wrapping_mul(6364136223846793005)
        .wrapping_add(1442695040888963407);
    ((*seed >> 32) as usize) % bound
}

fn main() {
    assert_eq!(a::EXPLANATION, b::EXPLANATION);
    let probe = json!({"config":{"model":{"provider":"fixture","name":"model"}}});
    assert_eq!(a::Model::selected(&probe), b::Model::selected(&probe));
    let labels_a = a::Model {
        provider: "fixture".into(),
        name: "model".into(),
    }
    .label();
    let labels_b = b::Model {
        provider: "fixture".into(),
        name: "model".into(),
    }
    .label();
    assert_eq!(labels_a, labels_b);
    for s in 0..4096 {
        let mut rng = s;
        let rows = (0..next(&mut rng, 80))
            .map(|_| {
                let origin = ["direct", "direct", "direct", "helper"][next(&mut rng, 4)];
                let status = ["completed", "completed", "running"][next(&mut rng, 3)];
                let model = ["model", "other", ""][next(&mut rng, 3)];
                let provider = ["fixture", "fixture", "other", ""][next(&mut rng, 4)];
                let finished = [
                    Value::Null,
                    json!(-8),
                    json!(0),
                    json!(2),
                    json!(2),
                    json!(6),
                    json!(i64::MAX),
                ][next(&mut rng, 7)]
                .clone();
                let started = [
                    Value::Null,
                    json!(-3),
                    json!(0),
                    json!(2),
                    json!(7),
                    json!(i64::MIN),
                ][next(&mut rng, 6)]
                .clone();
                let output = [Value::Null, json!(-1), json!(0), json!(9), json!(1.4)]
                    [next(&mut rng, 5)]
                .clone();
                json!({"origin":origin,"status":status,"model":{"provider":provider,"model":model},
                "started_at_ms":started,"finished_at_ms":finished,"usage":{"output_tokens":output}})
            })
            .collect::<Vec<_>>();
        let v = json!({"requests": rows});
        for selected in [None, Some(("fixture", "model")), Some(("other", ""))] {
            assert_eq!(
                take_a(v.clone(), selected),
                take_b(v.clone(), selected),
                "seed {s}"
            );
        }
    }
    println!("12,288 exact before/after result pairs");
}
