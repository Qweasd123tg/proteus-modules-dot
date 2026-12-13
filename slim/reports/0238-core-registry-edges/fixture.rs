// Production builder, contracts, and six renderers, with no app or subprocess.
pub use proteus_contracts::{contracts, domain};
mod diagnostic_table;
mod tool_diagnostics;
mod core {
    use crate::domain::{ConfiguredMcpServerConfig, ModuleManifest};
    use serde::{Deserialize, Serialize};
    use std::collections::BTreeMap;

    // The topology code only observes AppConfig.tools.enabled. Construct the
    // production ToolsConfig inside a minimal parent instead of starting Core.
    #[derive(Debug, Clone, Default)]
    pub struct AppConfig {
        pub tools: ToolsConfig,
    }
    include!("core/fixture_parts.rs");
    mod types;
    pub use types::*;
    mod agent_control;
    mod core_slots;
    mod topology;
    pub use topology::*;
    mod topology_render;
    pub use topology_render::*;
    #[cfg(test)]
    mod oracle;
}
