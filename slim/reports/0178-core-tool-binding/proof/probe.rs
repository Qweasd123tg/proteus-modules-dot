// Standalone proof injection only (sibling module to existing workflow_host/batch_tests.rs).
use super::*;
use crate::contracts::{ApprovalRequest, ApprovalResponse, ApprovalTransport, RequestOrigin};
use std::time::Duration;

struct Echo {
    timeout: Option<u64>,
    wait: bool,
    agent: bool,
}
#[async_trait]
impl Tool for Echo {
    fn spec(&self) -> ToolSpec {
        let mut spec = ToolSpec::new(
            "echo",
            "fixture",
            json!({"type":"object"}),
            ToolSafety::ReadOnly,
        );
        spec.timeout_ms = self.timeout;
        spec
    }
    async fn invoke(&self, call: &ToolCall, ctx: ToolContext) -> Result<ToolResult> {
        assert!(ctx.host.is_some());
        assert_eq!(ctx.cwd, std::path::PathBuf::from("/tmp"));
        assert_eq!(ctx.user_input.is_some(), self.agent);
        assert_eq!(ctx.attribution.agent.is_some(), self.agent);
        assert_eq!(ctx.conversation_session_id.is_some(), self.agent);
        assert_eq!(
            ctx.task.as_ref().map(|task| task.text.as_str()),
            self.agent.then_some("batch probes")
        );
        if self.wait {
            if self.timeout == Some(0) {
                tokio::time::sleep(Duration::from_millis(10)).await;
            } else {
                ctx.cancellation.cancelled().await;
                anyhow::bail!("settled after cancellation");
            }
        }
        let n = call.args["n"].as_u64().unwrap_or(0) as usize;
        let width = if call.args["utf"].as_bool().unwrap_or(false) {
            4
        } else {
            1
        };
        let data = (if width == 1 { "x" } else { "🙂" }).repeat(n / width) + &"x".repeat(n % width);
        let mut result = ToolResult::ok(call.id.clone(), "ok");
        match call.args["shape"].as_str().unwrap_or("output") {
            "both" => {
                result.output = data.clone();
                result.error = Some(data);
                result.ok = false;
            }
            "error" => {
                result.error = Some(data);
                result.ok = false;
            }
            _ => result.output = data,
        }
        Ok(result.with_metadata(json!({"invariant":"A"})))
    }
}

struct Ask;
impl ApprovalPolicy for Ask {
    fn evaluate(&self, _: &ToolCall, _: &PolicyContext) -> PolicyDecision {
        PolicyDecision::Ask {
            reason: "fixture".into(),
        }
    }
    fn evaluate_visibility(&self, _: &PolicyVisibilityContext) -> PolicyDecision {
        PolicyDecision::Ask {
            reason: "fixture".into(),
        }
    }
}
struct Transport {
    approve: bool,
    origin: RequestOrigin,
}
#[async_trait]
impl ApprovalTransport for Transport {
    fn can_request_approval(&self) -> bool {
        true
    }
    async fn request_approval(&self, request: ApprovalRequest) -> Result<ApprovalResponse> {
        assert_eq!(request.origin.as_ref(), Some(&self.origin));
        assert_eq!(request.cwd, std::path::PathBuf::from("/tmp"));
        assert_eq!(request.reason, "fixture");
        assert_eq!(request.tool_spec.as_ref().unwrap().name, "echo");
        Ok(if self.approve {
            ApprovalResponse::approve()
        } else {
            ApprovalResponse::deny("no")
        })
    }
}
fn make_host(agent: bool, timeout: Option<u64>, wait: bool, approve: bool) -> WorkflowHostRuntime {
    let mut tools = ToolRegistry::new();
    tools
        .register(Echo {
            timeout,
            wait,
            agent,
        })
        .unwrap();
    let mut host = host(tools, Arc::new(Ask));
    if agent {
        host = with_agent(host);
    }
    match &mut host.ctx {
        WorkflowInvocationContext::Agent(a) => {
            a.thread_label = Some("agent-name".into());
            a.execution.approval = Arc::new(Transport {
                approve,
                origin: RequestOrigin::for_turn(
                    a.execution.scope.execution_id,
                    a.thread_id,
                    a.turn_id,
                )
                .with_label("agent-name"),
            });
        }
        WorkflowInvocationContext::Execution(e) => {
            e.execution.approval = Arc::new(Transport {
                approve,
                origin: RequestOrigin::for_execution(e.execution.scope.execution_id),
            })
        }
    }
    host
}
fn record(file: &mut std::fs::File, agent: bool, kind: &str, mut result: ToolResult) {
    use std::io::Write;
    if let Some(meta) = result.metadata.as_object_mut() {
        meta.remove("duration_ms");
    }
    let digest = ring::digest::digest(&ring::digest::SHA256, &serde_json::to_vec(&result).unwrap());
    writeln!(file, "{} {} {} {:?}", agent, kind, result.call_id, digest).unwrap();
}
async fn deadline(agent: bool, timeout: Option<u64>) -> ToolResult {
    let host = make_host(agent, timeout, true, true);
    let result = tokio::time::timeout(
        Duration::from_secs(37),
        host.execute_tool(task(), call("deadline", "echo")),
    )
    .await
    .unwrap()
    .unwrap();
    if timeout == Some(0) {
        assert!(result.ok);
    } else {
        assert!(!result.ok);
        assert_eq!(result.metadata["timed_out"], true);
        assert_eq!(result.metadata["timeout_ms"], timeout.unwrap_or(30_000));
    }
    result
}
#[tokio::test]
async fn arch23_limits_and_attribution() {
    let mut out = std::fs::File::create(std::env::var("ARCH23_TRACE").unwrap()).unwrap();
    for agent in [false, true] {
        let host = make_host(agent, None, false, true);
        let visible = host.visible_tools(task().cwd).await.unwrap();
        assert_eq!(visible.len(), 1);
        assert_eq!(visible[0].name, "echo");
        let selected = host
            .select_tools(ToolSelectionRequest::new(task()))
            .await
            .unwrap();
        assert_eq!(selected.output.tools, visible);
        for n in [0usize, 1, 199_999, 200_000, 200_001, 200_002, 275_003] {
            for utf in [false, true] {
                for shape in ["output", "error", "both"] {
                    let id = format!("{n}-{utf}-{shape}");
                    let result = host
                        .execute_tool(
                            task(),
                            ToolCall::new(id, "echo", json!({"n":n,"utf":utf,"shape":shape})),
                        )
                        .await
                        .unwrap();
                    assert_eq!(result.metadata["invariant"], "A");
                    assert_eq!(
                        result.metadata.get("max_output_bytes").is_some(),
                        n > 200_000
                    );
                    if n > 200_000 {
                        assert_eq!(result.metadata["max_output_bytes"], 200_000);
                    }
                    for key in ["output", "error"] {
                        let actual = if key == "output" {
                            result.output.as_str()
                        } else {
                            result.error.as_deref().unwrap_or("")
                        };
                        let long = n > 200_000 && (shape == key || shape == "both");
                        assert!(actual.len() <= 200_000);
                        assert_eq!(
                            result.metadata.get(&format!("{key}_truncated")).is_some(),
                            long
                        );
                        if long {
                            assert_eq!(result.metadata[format!("{key}_original_bytes")], n);
                            assert!(actual.contains(&format!("[tool {key} truncated:")));
                        }
                    }
                    record(&mut out, agent, "cap", result);
                }
            }
        }
        let rejected = make_host(agent, None, false, false)
            .execute_tool(task(), call("rejected", "echo"))
            .await
            .unwrap();
        assert!(!rejected.ok);
        assert_eq!(rejected.error.as_deref(), Some("no"));
        record(&mut out, agent, "deny", rejected);
        host.ctx.execution().scope.cancellation.cancel();
        assert_eq!(
            host.visible_tools(task().cwd)
                .await
                .unwrap_err()
                .to_string(),
            "turn canceled by client"
        );
        assert_eq!(
            host.execute_tool(task(), call("cancel", "echo"))
                .await
                .unwrap_err()
                .to_string(),
            "turn canceled by client"
        );
        for timeout in [0, 8] {
            record(
                &mut out,
                agent,
                &format!("timeout-{timeout}"),
                deadline(agent, Some(timeout)).await,
            );
        }
    }
    let (detached, agent) = tokio::join!(deadline(false, None), deadline(true, None));
    record(&mut out, false, "default", detached);
    record(&mut out, true, "default", agent);
}
