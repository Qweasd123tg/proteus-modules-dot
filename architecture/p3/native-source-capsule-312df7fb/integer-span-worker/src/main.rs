//! Standalone 06h process fixture. No tools, model calls, host callbacks or side effects.
mod contract;

use anyhow::{Result, bail, ensure};
use contract::{MAX_VALUES, MODULE_ID, SpanFamily, SpanRequest, SpanResponse};

fn measure(request: SpanRequest) -> Result<SpanResponse> {
    let [first, rest @ ..] = request.values.as_slice() else {
        bail!("integer_span expects 1..=64 values");
    };
    ensure!(
        rest.len() < MAX_VALUES,
        "integer_span expects 1..=64 values"
    );
    let first = *first;
    let (min, max) = rest.iter().fold((first, first), |(min, max), &value| {
        (min.min(value), max.max(value))
    });
    Ok(SpanResponse {
        min,
        max,
        // The rest-length gate above makes this conversion exact.
        count: (rest.len() + 1) as u32,
    })
}

fn main() -> Result<()> {
    proteus_module_sdk::run_unary_family::<SpanFamily, _>(|binding| {
        ensure!(
            binding.module_id == MODULE_ID,
            "unsupported integer_span export"
        );
        ensure!(
            binding
                .module_config
                .as_object()
                .is_some_and(|c| c.is_empty()),
            "integer_span fixture requires exactly {{}} as module_config"
        );
        Ok(measure)
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strict_typed_wire_values() {
        for malformed in [
            r#"{}"#,
            r#"{"values":null}"#,
            r#"{"values":[1.0]}"#,
            r#"{"values":["1"]}"#,
            r#"{"values":[2147483648]}"#,
            r#"{"values":[-2147483649]}"#,
            r#"{"values":[1],"unrecognized":true}"#,
            r#"{"values":[1],"values":[2]}"#,
        ] {
            assert!(
                serde_json::from_str::<SpanRequest>(malformed).is_err(),
                "accepted {malformed}"
            );
        }
        let request =
            serde_json::from_str::<SpanRequest>(r#"{"values":[2147483647,-2147483648,9]}"#)
                .unwrap();
        let response = measure(request).unwrap();
        assert_eq!(
            serde_json::to_string(&response).unwrap(),
            r#"{"min":-2147483648,"max":2147483647,"count":3}"#
        );
    }

    #[test]
    fn rejects_outside_bounds_and_preserves_duplicates() {
        for count in [0, MAX_VALUES + 1] {
            let error = measure(SpanRequest {
                values: vec![-9; count],
            })
            .unwrap_err();
            assert_eq!(error.to_string(), "integer_span expects 1..=64 values");
        }
        for count in [1, MAX_VALUES] {
            assert_eq!(
                measure(SpanRequest {
                    values: vec![-9; count],
                })
                .unwrap(),
                SpanResponse {
                    min: -9,
                    max: -9,
                    count: u32::try_from(count).unwrap(),
                }
            );
        }
    }
}
