// Attach to a disposable Proteus Core library as a child module. No broker is launched.
use crate::{
    contracts::PROCESS_POLICY_CONTRACT_VERSION,
    process_adapters::{ProcessComponentConfig, ProcessComponentLauncher, ProcessExportConfig},
};
use anyhow::Result;
use proteus_contracts::standard_process_authority::PROCESS_CONTRACT_AUTHORITIES;
use proteus_module_protocol::{ProcessComponentBinding, ProcessExportBinding};
use serde_json::json;
use std::{collections::HashSet, mem::size_of};

pub fn owner_gate(shared: bool) -> Result<()> {
    let source: ProcessComponentConfig = serde_json::from_value(json!({
        "command":"never-launched",
        "exports":{"policy":{"one":{},"two":{"timeout_ms":321}}}
    }))?;
    let mut entries = Vec::new();
    for id in ["two", "one"] {
        entries.push(ProcessExportBinding::new(
            "policy",
            id,
            PROCESS_POLICY_CONTRACT_VERSION,
            json!({"nested":[{"id":id,"text":"x".repeat(65536)}]}),
        )?);
    }
    let binding = ProcessComponentBinding::new("probe", entries, PROCESS_CONTRACT_AUTHORITIES)?;
    let launcher = ProcessComponentLauncher::new(source.clone(), binding)?;
    let original = launcher.export("policy", "two")?;
    let copies = vec![original; 16];
    drop(launcher);
    let admitted = &copies[0].binding_for(&source).unwrap().exports()[0];
    let text = |binding: &ProcessExportBinding| {
        let value = binding.module_config["nested"][0]["text"].as_str().unwrap();
        assert_eq!(value.len(), 65536);
        value.as_ptr()
    };
    let mut addresses = HashSet::from([text(admitted)]);
    for c in &copies {
        assert_eq!(c.binding(), admitted);
        assert_eq!(c.timeout(17).as_millis(), 321);
        assert_eq!(std::ptr::eq(c.binding(), admitted), shared);
        addresses.insert(text(c.binding()));
    }
    println!(
        "handles={} canonical=1 payload_len=65536 distinct_text_buffers={} inline_handle_bytes={} same_binding={shared}",
        copies.len(),
        addresses.len(),
        size_of::<ProcessExportConfig>()
    );
    assert_eq!(addresses.len(), if shared { 1 } else { 17 });
    Ok(())
}
