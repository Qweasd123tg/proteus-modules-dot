//! Standalone fixture: sort the validated batch and sum equal-value runs.
mod worker;

use proteus_contracts::record_store::AggregateResult;

fn main() -> anyhow::Result<()> {
    worker::run(|mut values| {
        values.sort_unstable();
        let sum = values
            .chunk_by(|left, right| left == right)
            .map(|group| i64::from(group[0]) * group.len() as i64)
            .sum();
        AggregateResult {
            count: values.len() as u32,
            sum,
            min: values[0],
            max: values[values.len() - 1],
        }
    })
}
