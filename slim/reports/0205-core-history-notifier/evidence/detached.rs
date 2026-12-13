use crate::contracts::{AgentControlHandle, AgentControlRequest, AgentWorkflowContext};
impl super::ProcessAgentControl {
    pub(super) async fn spawn_detached_workflow(
        &self,
        _: AgentControlRequest,
        _: AgentWorkflowContext,
    ) -> anyhow::Result<AgentControlHandle> {
        unreachable!()
    }
}
