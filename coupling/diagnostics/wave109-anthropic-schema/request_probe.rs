use crate::domain::{CacheHints, ModelRef, ToolChoice, ToolSafety, ToolSpec, ToolSurface};
use crate::model_standard::{
    CanonicalMessage, CanonicalModelRequest, InstructionBlock, InstructionKind, MessageRole,
    ModelOperation,
};
use serde_json::json;

fn encode(req: CanonicalModelRequest, cache: &AnthropicPromptCacheConfig) -> anyhow::Result<Value> {
    #[cfg(owned_wire)]
    {
        request::to_anthropic_request_with_cache(req, cache)
    }
    #[cfg(not(owned_wire))]
    {
        request::to_anthropic_request_with_cache(&req, cache)
    }
}
fn tool(name: &str, schema: Value, surface: ToolSurface) -> ToolSpec {
    ToolSpec::new(name, "  comment \u{3000} 🦀 ", schema, ToolSafety::ReadOnly)
        .with_surface(surface)
}
fn req(body: &str, legacy: bool) -> CanonicalModelRequest {
    let mut history = vec![CanonicalMessage::text(MessageRole::User, body)];
    if legacy {
        history.insert(
            0,
            CanonicalMessage::text(MessageRole::System, " legacy \u{2003} "),
        );
    }
    CanonicalModelRequest::new(ModelRef::new("fixture", "fixture"), history)
}
pub(crate) fn run() {
    let schemas = [
        Value::Null,
        json!({}),
        json!({"type":"object","additionalProperties":false,"properties":{"z":{"type":"number","default":-0.0},"α":{"type":"string","description":"\0\t escapes"}},"required":["z"]}),
        json!([null,{"nested":[{"more":true},"value"]}]),
    ];
    let mut rows = vec![];
    for enabled in [false, true] {
        for legacy in [false, true] {
            for canonical in [false, true] {
                let cfg = AnthropicPromptCacheConfig::from_provider_config(
                    &json!({"prompt_cache":enabled,"prompt_cache_ttl":"1h"}),
                );
                for hint in [(false, false), (true, false), (false, true), (true, true)] {
                    for (index, schema) in schemas.iter().enumerate() {
                        for shape in 0..5 {
                            let mut request = req("question 🧪", legacy)
                                .with_cache(CacheHints::new(hint.0, hint.1));
                            if canonical {
                                request.instructions.push(InstructionBlock::new(
                                    InstructionKind::Developer,
                                    "canonical",
                                    100,
                                ));
                            }
                            request.tool_choice = if index % 2 == 0 {
                                ToolChoice::Required
                            } else {
                                ToolChoice::Tool("other".into())
                            };
                            request.tools = match shape {
                                0 => vec![],
                                1 => vec![tool("first", schema.clone(), ToolSurface::function())],
                                2 => vec![
                                    tool("first", Value::Null, ToolSurface::strict_function()),
                                    tool("other", schema.clone(), ToolSurface::workflow_function()),
                                ],
                                3 => vec![tool(
                                    "first",
                                    schema.clone(),
                                    ToolSurface::freeform_lark("start: \"text\""),
                                )],
                                4 => vec![
                                    tool("first", schema.clone(), ToolSurface::function()),
                                    tool(
                                        "other",
                                        Value::Null,
                                        ToolSurface::freeform_lark("start: \"text\""),
                                    ),
                                ],
                                _ => unreachable!(),
                            };
                            let rendered = encode(request, &cfg);
                            assert_eq!(rendered.is_ok(), shape < 3);
                            rows.push(match rendered {
                                Ok(body) => json!({"body":body}),
                                Err(e) => json!({"error":e.to_string()}),
                            });
                        }
                    }
                }
            }
        }
    }
    let cache = AnthropicPromptCacheConfig::default();
    let mut compact = req("fixture", true);
    compact.operation = ModelOperation::Compact;
    rows.push(json!({"error":encode(compact,&cache).unwrap_err().to_string()}));
    println!("{} exact encoder cases", rows.len());
    std::fs::write(
        std::env::args().nth(1).unwrap(),
        serde_json::to_vec(&rows).unwrap(),
    )
    .unwrap();

    let payload = "a".repeat(1_048_576);
    let schema =
        json!({"type":"object","description":payload,"properties":{"fixture":{"type":"string"}}});
    let request =
        req("fixture", false).with_tools(vec![tool("inert", schema, ToolSurface::function())]);
    let schema_ptr = request.tools[0].input_schema["description"]
        .as_str()
        .unwrap()
        .as_ptr();
    let (encoded, calls, bytes) = crate::measured(move || encode(request, &cache));
    let encoded = encoded.unwrap();
    let out = encoded["tools"][0]["input_schema"]["description"]
        .as_str()
        .unwrap();
    assert_eq!(out.len(), 1_048_576);
    assert_eq!(out.as_ptr() == schema_ptr, cfg!(owned_wire));
    println!("1-MiB schema: alloc/realloc {calls}, requested bytes {bytes}");
}
