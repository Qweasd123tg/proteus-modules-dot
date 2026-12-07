//! Test-only family vocabulary; identical source can be included by the host witness.
use proteus_module_sdk::protocol::{UnaryProcessContract, UnaryProcessFamily};
use serde::{Deserialize, Serialize};

pub const SLOT: &str = "integer_span";
pub const VERSION: &str = "v1";
pub const METHOD: &str = "integer_span.measure";
pub const MODULE_ID: &str = "fixture.integer_span";
pub const MAX_VALUES: usize = 64;
pub static CONTRACT: UnaryProcessContract = UnaryProcessContract::new(SLOT, VERSION, &[METHOD]);

pub struct SpanFamily;

impl UnaryProcessFamily for SpanFamily {
    type Request = SpanRequest;
    type Response = SpanResponse;
    const CONTRACT: &'static UnaryProcessContract = &self::CONTRACT;
}

#[derive(Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SpanRequest {
    pub values: Vec<i32>,
}

#[derive(Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SpanResponse {
    pub min: i32,
    pub max: i32,
    pub count: u32,
}
