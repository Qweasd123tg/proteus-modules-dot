use crate::domain::{
    FileSearchHostedToolConfig, HostedToolConfig, ModelRef, ToolChoice, ToolSafety, ToolSpec,
    ToolSurface, WebSearchHostedToolConfig,
};
use crate::model_standard::{CanonicalMessage, CanonicalModelRequest, MessageRole};
use serde_json::json;

fn web(include_sources: bool) -> ToolSpec {
    ToolSpec::new("web", "inert", json!({}), ToolSafety::ReadOnly).with_surface(
        ToolSurface::provider_hosted(HostedToolConfig::WebSearch {
            config: WebSearchHostedToolConfig::new(
                None,
                vec!["example.test".into()],
                vec![],
                Some(false),
                include_sources,
            ),
        }),
    )
}
fn file(include_results: bool) -> ToolSpec {
    ToolSpec::new("file", "inert", json!({}), ToolSafety::ReadOnly).with_surface(
        ToolSurface::provider_hosted(HostedToolConfig::FileSearch {
            config: FileSearchHostedToolConfig::new(
                vec!["vs_fixture".into()],
                Some(2),
                include_results,
            ),
        }),
    )
}
fn fixture() -> CanonicalModelRequest {
    CanonicalModelRequest::new(
        ModelRef::new("fixture", "fixture"),
        vec![CanonicalMessage::text(MessageRole::User, "α 🦀")],
    )
}
fn profile(enable_max: bool) -> model_profile::OpenAiModelProfile {
    let mut config = json!({"capabilities":{"hosted_tools":["web_search","file_search"]}});
    if enable_max {
        config["hosted_tools"] = json!({"web_search":{},"max_tool_calls":7});
    }
    model_profile::OpenAiModelProfile::from_provider_config(&config).unwrap()
}
pub(crate) fn run() {
    let mut results = vec![];
    let f = ToolSpec::new(
        "local",
        "nonexecuting fixture",
        json!({"type":"object"}),
        ToolSafety::ReadOnly,
    );
    for max in [false, true] {
        for web_sources in [false, true] {
            for file_results in [false, true] {
                for effort in [false, true] {
                    for summary in [false, true] {
                        for mode in 0..7 {
                            let tools = match mode {
                                0 => vec![],
                                1 => vec![f.clone()],
                                2 => vec![f.clone(), web(web_sources)],
                                3 => vec![file(file_results), f.clone()],
                                4 => vec![web(web_sources), file(file_results)],
                                5 => vec![
                                    file(false),
                                    f.clone(),
                                    web(false),
                                    file(file_results),
                                    web(web_sources),
                                ],
                                6 => vec![
                                    file(file_results),
                                    web(web_sources),
                                    file(false),
                                    web(false),
                                ],
                                _ => unreachable!(),
                            };
                            for choice in [
                                ToolChoice::Auto,
                                ToolChoice::None,
                                ToolChoice::Required,
                                ToolChoice::Tool("web".into()),
                                ToolChoice::Tool("local".into()),
                                ToolChoice::Tool("absent".into()),
                            ] {
                                let mut request = fixture().with_tools(tools.clone());
                                request.reasoning.effort = effort.then(|| "low".to_owned());
                                request.reasoning.summary = summary;
                                request.tool_choice = choice.clone();
                                let p = profile(max);
                                let cache = OpenAiPromptCacheConfig::default();
                                let output =
                                    request::to_openai_request_with_cache(&request, &cache, &p);
                                let expect_err = matches!(choice, ToolChoice::Tool(name) if !tools.is_empty() && !tools.iter().any(|tool| tool.name==name));
                                assert_eq!(output.is_err(), expect_err);
                                results.push(match output {
                                    Ok(body) => {
                                        let mut expected = vec![];
                                        if file_results && matches!(mode, 3 | 4 | 5 | 6) {
                                            expected.push("file_search_call.results");
                                        }
                                        if effort || summary {
                                            expected.push("reasoning.encrypted_content");
                                        }
                                        if web_sources && matches!(mode, 2 | 4 | 5 | 6) {
                                            expected.push("web_search_call.action.sources");
                                        }
                                        assert_eq!(body["include"], json!(expected));
                                        assert_eq!(
                                            body.get("max_tool_calls"),
                                            (max && mode >= 2).then_some(&json!(7))
                                        );
                                        json!({"body":body})
                                    }
                                    Err(e) => json!({"error":e.to_string()}),
                                });
                            }
                        }
                    }
                }
            }
        }
    }
    let out = std::env::args_os().nth(1).unwrap();
    println!("{} exact encoder cases", results.len());
    std::fs::write(out, serde_json::to_vec(&results).unwrap()).unwrap();
    for (label, tools, summary) in [
        ("plain", vec![], false),
        ("reasoning-only", vec![], true),
        ("both hosted + reasoning", vec![web(true), file(true)], true),
        (
            "128 ordinary + 2 hosted",
            (0..128)
                .map(|i| {
                    ToolSpec::new(
                        format!("t{i}"),
                        "fixture",
                        json!({"type":"object"}),
                        ToolSafety::ReadOnly,
                    )
                })
                .chain([web(true), file(true)])
                .collect(),
            true,
        ),
    ] {
        let mut req = fixture().with_tools(tools);
        req.reasoning.summary = summary;
        let p = profile(true);
        let cache = OpenAiPromptCacheConfig::default();
        let (result, calls, bytes) =
            crate::measured(|| request::to_openai_request_with_cache(&req, &cache, &p));
        assert!(result.unwrap().get("include").is_some());
        println!("{label}: alloc/realloc {calls}, requested bytes {bytes}");
    }
}
