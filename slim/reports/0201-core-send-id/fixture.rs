// External test crate: all production paths below point at the selected tree.
// Synthetic peer and parent transports never spawn a subprocess or use a model.
pub(crate) use proteus_contracts::{contracts, domain, model_standard};
mod core {
    pub struct ModelConfig;
}
mod mailbox;
include!("summary.rs");
#[path = "process.rs"]
mod process;
