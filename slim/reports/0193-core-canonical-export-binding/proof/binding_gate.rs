// Test-only A/B supplement. In disposable checkouts attach to lib.rs; not a production file.
use crate::{
    contracts::{PROCESS_MODEL_CONTRACT_VERSION, PROCESS_POLICY_CONTRACT_VERSION},
    core::AppConfig,
    process_adapters::{ProcessComponentLauncher, ProcessExportConfig},
};
use anyhow::Result;
use proteus_contracts::standard_process_authority::PROCESS_CONTRACT_AUTHORITIES;
use proteus_module_protocol::{ProcessComponentBinding, ProcessExportBinding};
use serde_json::json;
use std::time::Duration;

#[test]
fn binding_order_does_not_define_export_identity_or_cache_identity() -> Result<()> {
    let identities = [
        ("model", "default", PROCESS_MODEL_CONTRACT_VERSION, 101),
        ("policy", "default", PROCESS_POLICY_CONTRACT_VERSION, 202),
        ("model", "*", PROCESS_MODEL_CONTRACT_VERSION, 303),
    ];
    let workspace = tempfile::tempdir()?;
    let build = |generation: &str, order: [usize; 3]| -> Result<Vec<ProcessExportConfig>> {
        let source: AppConfig = serde_json::from_value(json!({
            "components":{"probe":{
                "command":"not-a-real-worker",
                "exports":{
                    "model":{"default":{"timeout_ms":101},"*":{}},
                    "policy":{"default":{"timeout_ms":202}}
                }
            }},
            "module_config":{
                "model":{"default":{"nested":[{"generation":generation}]}},
                "policy":{"default":{"fixed":true}}
            }
        }))?;
        let config = source.components["probe"].clone();
        config.validate_for("probe", "components.probe")?;
        let mut admitted = Vec::new();
        for index in order {
            let (slot, id, version, _) = identities[index];
            admitted.push(ProcessExportBinding::new(
                slot,
                id,
                version,
                source.process_export_config(slot, id)?,
            )?);
        }
        let binding =
            ProcessComponentBinding::new("probe", admitted, PROCESS_CONTRACT_AUTHORITIES)?;
        let launcher = ProcessComponentLauncher::new(config, binding)?;
        for (slot, id) in [("model", "missing"), ("model", "Default"), ("policy", "*")] {
            assert_eq!(
                launcher.export(slot, id).unwrap_err().to_string(),
                format!("component \"probe\" has no configured export {slot}/{id}")
            );
        }
        let mut retained = Vec::new();
        for (slot, id, version, expected_ms) in identities {
            let handle = launcher.export(slot, id)?;
            let authority = handle.authority()?;
            assert_eq!((handle.slot(), handle.module_id()), (slot, id));
            assert_eq!(
                (authority.slot, authority.contract_version),
                (slot, version)
            );
            assert_eq!(
                handle.binding().module_config,
                source.process_export_config(slot, id)?
            );
            assert_eq!(handle.timeout(303), Duration::from_millis(expected_ms));
            retained.push(handle.clone());
        }
        Ok(retained)
    };
    let a = build("A", [0, 1, 2])?;
    let keys = |handles: &[ProcessExportConfig]| -> Result<Vec<[u8; 32]>> {
        handles
            .iter()
            .map(|h| h.execution_key(workspace.path()))
            .collect()
    };
    let old = keys(&a)?;
    assert_eq!(a[2].binding().module_config, json!({}));
    for order in [
        [0, 1, 2],
        [0, 2, 1],
        [1, 0, 2],
        [1, 2, 0],
        [2, 0, 1],
        [2, 1, 0],
    ] {
        assert_eq!(keys(&build("A", order)?)?, old);
        let next = keys(&build("B", order)?)?;
        assert_ne!(next[0], old[0]);
        assert_eq!(next[1..], old[1..]);
        assert_eq!(keys(&a)?, old);
        assert_eq!(a[0].binding().module_config["nested"][0]["generation"], "A");
    }
    Ok(())
}
