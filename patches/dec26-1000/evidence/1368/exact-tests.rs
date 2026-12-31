mod util {
    use proteus_contracts::{
        process_module::{ProcessModuleError, ProcessModuleResult, ToolModuleInvocationContext},
        tool_support::{ToolCallDto, parse_call, parse_invocation_context},
    };
    pub(crate) use proteus_contracts::tool_support::{
        err_result, ok_result, required_string, workspace_file_for_atomic_write, workspace_path,
    };
    pub(crate) fn parse_invocation(
        call_json: String,
        context_json: String,
    ) -> ProcessModuleResult<(ToolCallDto, ToolModuleInvocationContext)> {
        let call = parse_call(&call_json).map_err(ProcessModuleError::new)?;
        drop(call_json);
        let context = parse_invocation_context(&context_json).map_err(ProcessModuleError::new)?;
        Ok((call, context))
    }
}
mod edit;
use edit::EditFileTool;
use proteus_contracts::{
    contracts::ExecutionAttribution,
    domain::new_execution_id,
    process_module::{ProcessModuleError,ToolModule,ToolModuleHost,ToolModuleInvocationContext},
};
use serde_json::{Value,json};
struct TestToolHost;
impl ToolModuleHost for TestToolHost {
    fn is_cancelled(&self)->Result<bool,ProcessModuleError>{ Ok(false) }
}
fn invoke<T:ToolModule>(tool:&T,cwd:&std::path::Path,args:Value)->Value{
    let call=json!({"id":"call_test","name":"edit_file","args":args});
    let context=ToolModuleInvocationContext{
        skills:Default::default(),cwd:cwd.to_path_buf(),
        attribution:ExecutionAttribution::detached(new_execution_id()),config:json!({}),
    };
    let mut host=TestToolHost;
    serde_json::from_str(&tool.invoke_json(call.to_string(),serde_json::to_string(&context).unwrap(),&mut host).unwrap()).unwrap()
}
include!("integration-snippet.rs");
