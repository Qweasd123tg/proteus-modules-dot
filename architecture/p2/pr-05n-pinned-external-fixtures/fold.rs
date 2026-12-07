//! Standalone fixture: one pass over the validated integer batch.
mod worker;

use proteus_contracts::record_store::AggregateResult;

fn main() -> anyhow::Result<()> {
    worker::run(|values| {
        let (sum, min, max) = values
            .iter()
            .fold((0_i64, i32::MAX, i32::MIN), |(sum, min, max), &value| {
                (sum + i64::from(value), min.min(value), max.max(value))
            });
        AggregateResult {
            count: values.len() as u32,
            sum,
            min,
            max,
        }
    })
}
