use crate::{ACTIVE, BYTES, CALLS, Relaxed};
use model_profile::OpenAiModelProfile;
use serde_json::{Value, json};
use std::{hint::black_box, io::Write};

#[test]
fn all_profile_wire_and_errors() {
    let mut out = std::fs::File::create(std::env::var_os("PROFILE_WIRE").unwrap()).unwrap();
    let base_urls = [
        None,
        Some(json!(null)),
        Some(json!(false)),
        Some(json!("")),
        Some(json!("malformed endpoint")),
        Some(json!("https://api.openai.com/v1")),
        Some(json!("https://api.openai.com/v1///")),
        Some(json!("https://api.openai.com/v1?x=y#f")),
        Some(json!("https://API.OpenAI.COM:443/v1")),
        Some(json!("https://api.openai.com/v1/models")),
        Some(json!("http://api.openai.com/v1")),
        Some(json!("https://local.example.invalid/v1")),
        Some(json!("https://bücher.example.invalid/v1")),
    ];
    let modes = [
        None,
        Some(json!(true)),
        Some(json!(false)),
        Some(json!(null)),
        Some(json!("true")),
        Some(json!(1)),
    ];
    let mut checked = 0usize;
    let mut write_config = |config: Value| {
        let output = match OpenAiModelProfile::from_provider_config(&config) {
            Ok(profile) => json!({
                "capabilities": profile.capabilities(Some(1232)),
                "metadata": profile.client_metadata,
                "verbosity": profile.effective_verbosity(),
                "tier": profile.service_tier,
                "store": profile.store,
                "hosted_tools": profile.hosted_tools.specs(),
                "hosted_tool_cap": profile.hosted_tools.max_tool_calls(),
            }),
            Err(error) => json!({"error":error.to_string()}),
        };
        serde_json::to_writer(&mut out, &output).unwrap();
        out.write_all(b"\n").unwrap();
        checked += 1;
    };
    for base in base_urls {
        for root in &modes {
            for nested in &modes {
                for mixture in [
                    json!({}),
                    json!({"capabilities":{"supports_image_input":true, "supports_reasoning_config":true},
                        "supports_json_schema":true, "support_verbosity":true,"verbosity":" high ",
                        "default_verbosity":"medium","service_tier":" standard ","client_metadata":{"hello":"🦀"}}),
                    json!({"capabilities":{"supports_image_input":"bad early capability"},
                        "supports_reasoning_config":true, "service_tier":23}),
                    json!({"capabilities":{"support_verbosity":true}, "verbosity":"bad",
                        "supports_image_input":"must not replace verbosity error"}),
                    json!({"capabilities":{"supports_json_schema":false},
                        "supports_json_schema":"explicit root shadowed", "client_metadata":{"x":null}}),
                ] {
                    let mut config = mixture;
                    if let Some(base) = &base {
                        config["base_url"] = base.clone();
                    }
                    if let Some(root) = root {
                        config["supports_compaction"] = root.clone();
                    }
                    if let Some(nested) = nested {
                        config["capabilities"]["supports_compaction"] = nested.clone();
                    }
                    write_config(config);
                }
            }
            for capabilities in [json!(null), json!(false), json!("capabilities"), json!([])] {
                let mut config = json!({"capabilities":capabilities});
                if let Some(base) = &base {
                    config["base_url"] = base.clone();
                }
                if let Some(root) = root {
                    config["supports_compaction"] = root.clone();
                }
                write_config(config);
            }
        }
    }
    println!("wire/diagnostic fixtures={checked}");
}

fn measured_profile(config: &Value) -> (anyhow::Result<OpenAiModelProfile>, usize, usize) {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let value = black_box(OpenAiModelProfile::from_provider_config(black_box(config)));
    ACTIVE.store(false, Relaxed);
    (value, CALLS.load(Relaxed), BYTES.load(Relaxed))
}

#[test]
fn explicit_state_overrides_host_default_without_changing_missing_fallback() {
    for (name, value, expectation) in [
        (
            "native-missing",
            json!({"base_url": "https://api.openai.com/v1"}),
            Ok(true),
        ),
        (
            "native-explicit-off",
            json!({"base_url": "https://api.openai.com/v1", "supports_compaction":false}),
            Ok(false),
        ),
        (
            "codex-explicit-on",
            json!({"base_url": "https://chatgpt.com/backend-api/codex", "supports_compaction":true}),
            Ok(true),
        ),
        (
            "go-explicit-off",
            json!({"base_url": "https://opencode.ai/inference/go/openai/v1", "supports_compaction":false, "capabilities":{"supports_image_input":true,"supports_parallel_tool_calls":true,"supports_reasoning_config":true}}),
            Ok(false),
        ),
        (
            "compatible-missing",
            json!({"base_url": "https://local.example.invalid/v1"}),
            Ok(false),
        ),
        (
            "compatible-explicit-nested",
            json!({"base_url": "https://local.example.invalid/v1", "capabilities":{"supports_compaction": true}, "supports_compaction": false}),
            Ok(true),
        ),
        (
            "malformed-nested-shadows-root",
            json!({"base_url": "https://api.openai.com/v1", "capabilities":{"supports_compaction": null}, "supports_compaction": true}),
            Err("openai capabilities.supports_compaction must be a boolean"),
        ),
        (
            "malformed-root",
            json!({"base_url": "https://api.openai.com/v1", "supports_compaction":"false"}),
            Err("openai supports_compaction must be a boolean"),
        ),
    ] {
        let (result, calls, bytes) = measured_profile(&value);
        let parsed = result
            .as_ref()
            .map(|profile| profile.supports_compaction)
            .map_err(ToString::to_string);
        assert_eq!(parsed, expectation.map_err(str::to_owned), "{name}");
        println!("{name}: alloc_calls={calls} alloc_bytes={bytes} result={parsed:?}");
    }
}
