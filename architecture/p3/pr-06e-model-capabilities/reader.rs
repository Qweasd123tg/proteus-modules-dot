use std::io::{self, Read};
#[cfg(legacy_contracts)]
use proteus_contracts::{domain::HostedToolKind, model_standard::ModelCapabilities};
#[cfg(not(legacy_contracts))]
use proteus_model_contracts::{HostedToolKind, ModelCapabilities};
use serde_json::{Value, json};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let arg = std::env::args().nth(1).unwrap_or_default();
    let caps = match arg.as_str() {
        "empty" => ModelCapabilities::empty(),
        "basic" => ModelCapabilities::basic_text_and_tools(),
        "hosted" => ModelCapabilities::basic_text_and_tools()
            .with_compaction(true)
            .with_streaming(true)
            .with_image_input(true)
            .with_provider_hosted_tools(vec![HostedToolKind::FileSearch, HostedToolKind::WebSearch])
            .with_max_input_tokens(Some(u32::MAX))
            .with_max_output_tokens(None),
        "read" => {
            // This small client consumes only the capabilities in a describe reply body.
            let mut input = String::new();
            io::stdin().read_to_string(&mut input)?;
            let body: Value = serde_json::from_str(&input)?;
            serde_json::from_value(body.get("capabilities").ok_or("no capabilities")?.clone())?
        }
        _ => return Err("expected empty, basic, hosted, or read".into()),
    };
    let names: Vec<_> = caps.provider_hosted_tools.iter().map(|v| v.as_str()).collect();
    println!("{}", serde_json::to_string(&json!({"capabilities": caps, "kind_names": names}))?);
    Ok(())
}
