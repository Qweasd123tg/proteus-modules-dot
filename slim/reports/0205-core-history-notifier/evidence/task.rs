use crate::{
    contracts::{AgentProfile, ToolRegistry},
    domain::ToolCall,
};
pub(crate) const TASK_TOOL: &str = "task";
pub(crate) fn calls_are_parallel_eligible(_: &[ToolCall], _: &[AgentProfile]) -> bool {
    unreachable!()
}
pub(super) fn register_task_tool(
    _: &mut ToolRegistry,
    _: Vec<AgentProfile>,
    _: u64,
) -> anyhow::Result<()> {
    unreachable!()
}
