#[test]
fn arch144_tps_projection() {
    // The two versions intentionally expose mean() in different private modules.
    #[allow(unused_imports)]
    use crate::{performance::*, sample::*};
    use std::io::{BufWriter, Write};

    fn row(start: Value, end: Value, output: Value) -> Value {
        json!({"origin":"direct","status":"completed","model":{"provider":"p","model":"m"},
            "started_at_ms":start,"finished_at_ms":end,
            "usage":{"output_tokens":output,"reasoning_output_tokens":77}})
    }
    fn latest_result(
        winner: Option<(i64, &Value)>,
    ) -> std::result::Result<Option<(&str, &str, u64, u64)>, &'static str> {
        let Some((end, row)) = winner else {
            return Ok(None);
        };
        let start = row["started_at_ms"]
            .as_i64()
            .ok_or("Провайдер не сообщил время начала запроса.")?;
        let ms = i128::from(end) - i128::from(start);
        if !(1..=i128::from(i64::MAX)).contains(&ms) {
            return Err("Длительность запроса неизвестна или некорректна.");
        }
        let output = row["usage"]["output_tokens"]
            .as_u64()
            .ok_or("Провайдер не сообщил число выходных токенов.")?;
        Ok(Some((
            row["model"]["provider"].as_str().unwrap_or(""),
            row["model"]["model"].as_str().unwrap_or(""),
            output,
            ms as u64,
        )))
    }
    let selected = Model {
        provider: "p".into(),
        name: "m".into(),
    };
    let empty = Model {
        provider: String::new(),
        name: String::new(),
    };
    let mut log =
        BufWriter::new(std::fs::File::create(std::env::var("TPS_TRACE").unwrap()).unwrap());
    let mut count = 0;
    let mut check = |doc: Value| {
        for sel in [None, Some(&selected), Some(&empty)] {
            let active = |r: &&Value| {
                r["origin"] == "direct"
                    && r["status"] == "completed"
                    && sel.is_none_or(|m| {
                        (
                            r["model"]["provider"].as_str().unwrap_or(""),
                            r["model"]["model"].as_str().unwrap_or(""),
                        ) == m.key()
                    })
            };
            let rows = doc["requests"].as_array();
            let winner = rows
                .into_iter()
                .flatten()
                .filter(active)
                .filter_map(|r| Some((r["finished_at_ms"].as_i64()?, r)))
                .max_by_key(|r| r.0);
            let expected = if rows.is_none() {
                Err("Журнал скорости недоступен для этого чата.")
            } else {
                latest_result(winner)
            };
            let actual = latest(doc.clone(), sel);
            let result = actual
                .as_ref()
                .map(|s| {
                    s.as_ref().map(|s| {
                        (
                            s.model.provider.as_str(),
                            s.model.name.as_str(),
                            s.output,
                            s.elapsed_ms,
                        )
                    })
                })
                .map_err(|e| *e);
            assert_eq!(result, expected, "case {count}");
            let number = |n: &Value| n.as_i64().or_else(|| n.as_f64().map(|v| v as i64));
            let mut total = (0_u128, 0_u128);
            for r in rows.into_iter().flatten().filter(active) {
                if let (Some(end), Some(start), Some(output)) = (
                    number(&r["finished_at_ms"]),
                    number(&r["started_at_ms"]),
                    r["usage"]["output_tokens"].as_u64(),
                ) {
                    let span = i128::from(end) - i128::from(start);
                    if (1..=i128::from(i64::MAX)).contains(&span) {
                        total.0 += u128::from(output);
                        total.1 += span as u128;
                    }
                }
            }
            let expected_mean = (!doc.is_null()).then(|| {
                let output = u64::try_from(total.0).ok()?;
                let ms = u64::try_from(total.1).ok()?;
                (ms != 0).then(|| (output as f64 * 1000.0 / ms as f64).to_bits())
            });
            let observed = mean(&doc, sel);
            let rate = observed.map(|v| v.map(f64::to_bits));
            assert_eq!(rate, expected_mean, "case {count}");
            writeln!(log, "{count} {result:?} {rate:?}").unwrap();
            if count % 32 == 0 {
                let measurement = actual.map_or_else(Measurement::Unmeasured, Measurement::Loaded);
                for precision in [Precision::Whole, Precision::Decimal] {
                    let live = (count % 64 == 0).then_some(0.3);
                    let popup = metrics_popup(
                        measurement.reading(sel.is_some()),
                        precision,
                        Rates {
                            live,
                            average: observed.flatten(),
                            ttft: Some(345.25),
                        },
                    );
                    writeln!(log, "ui {popup}").unwrap();
                }
            }
            count += 1;
        }
    };
    for doc in [
        Value::Null,
        json!(false),
        json!(17),
        json!({}),
        json!({"requests":null}),
        json!({"requests":{}}),
        json!({"requests":[]}),
        json!({"requests":[null,2,{},[]]}),
    ] {
        check(doc)
    }
    let times = json!([
        null,
        false,
        "1",
        i64::MIN,
        -1,
        0,
        0.5,
        1000,
        1000.75,
        2000,
        3000,
        i64::MAX,
        u64::MAX
    ]);
    let outputs = json!([null, -1, "3", 1.5, 0, 1, 99, u64::MAX]);
    let first = row(json!(1000), json!(2000), json!(60));
    for start in times.as_array().unwrap() {
        for end in times.as_array().unwrap() {
            for output in outputs.as_array().unwrap() {
                let mut r = row(start.clone(), end.clone(), output.clone());
                check(json!({"requests":[&r]}));
                check(json!({"requests":[&first,&r]}));
                check(json!({"requests":[&r,&first]}));
                r["model"] = Value::Null;
                check(json!({"requests":[&first,&r]}));
                r["model"] = json!({"provider":"p","model":"другая"});
                check(json!({"requests":[&first,&r]}));
                r["model"] = json!({"provider":"other","model":"m"});
                check(json!({"requests":[&first,&r]}));
                r["origin"] = json!("compaction");
                check(json!({"requests":[&first,&r]}));
                r["origin"] = json!("direct");
                r["status"] = json!("error");
                check(json!({"requests":[&first,&r]}));
            }
        }
    }
    let large = row(json!(0), json!(i64::MAX), json!(17));
    for n in [1, 2, 3, 5, 128, 1024, 4096] {
        check(json!({"requests":vec![large.clone();n]}));
        check(json!({"requests":vec![first.clone();n]}));
    }
    assert_eq!(count, (8 + 13 * 13 * 8 * 8 + 14) * 3);
    log.flush().unwrap();
}
