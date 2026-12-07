//! Distinct opt-in implementation; add this file to the standalone 06h fixture, not Core.
#[path = "../contract.rs"]
mod contract;

use anyhow::{Result, ensure};
use contract::{MAX_VALUES, MODULE_ID, SpanFamily, SpanRequest, SpanResponse};

fn sorted_span(mut request: SpanRequest) -> Result<SpanResponse> {
    ensure!(
        (1..=MAX_VALUES).contains(&request.values.len()),
        "sorted span expects between 1 and 64 integers"
    );
    request.values.sort_unstable();
    Ok(SpanResponse {
        min: request.values[0],
        max: request.values[request.values.len() - 1],
        count: request.values.len() as u32,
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
        Ok(sorted_span)
    })
}
