use crate::{
    contracts::{AgentControlRequest, AgentWorkflowContext},
    core::{ModelConfig, ProviderProfileConfig},
};
pub(super) struct ModelChoices {
    pub(super) presets: std::collections::BTreeMap<String, ProviderProfileConfig>,
    pub(super) defaults: Option<ModelConfig>,
}
impl ModelChoices {
    pub(super) fn resolve(
        &self,
        role: &super::config::ProcessRoleConfig,
        _: &AgentControlRequest,
        _: &AgentWorkflowContext,
    ) -> anyhow::Result<Option<ModelConfig>> {
        assert!(role.model.is_none() && self.presets.is_empty() && self.defaults.is_none());
        Ok(None)
    }
}
