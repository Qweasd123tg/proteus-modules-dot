// Append to process_adapters/client/cancellation_tests.rs in a disposable copy only.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn client_scope_survives_reset() -> anyhow::Result<()> {
    use std::{path::Path, sync::Arc, time::Duration};

    use proteus_module_protocol::{
        ProcessComponentBinding, ProcessExportBinding,
        v3::{ComponentBrokerError, ComponentBrokerErrorKind, InvocationTerminal},
    };
    use serde_json::{Value, json};

    use super::{ProcessExportClient, ProcessInvocationError, ProcessInvocationFailure};
    use crate::{
        contracts::{
            PROCESS_CONTEXT_BUILD_METHOD as BUILD, PROCESS_CONTEXT_CONTRACT_VERSION as CONTEXT,
            PROCESS_CONTEXT_PROVIDER_CONTRACT_VERSION as PROVIDER,
            PROCESS_CONTEXT_PROVIDER_METHOD as PROVIDE,
        },
        process_adapters::{ProcessComponentConfig, ProcessComponentLauncher},
    };

    let root = tempfile::tempdir()?;
    let worker = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../proteus-module-protocol/tests/fixtures/multiplex_worker.py");
    let config: ProcessComponentConfig = serde_json::from_value(json!({
        "command": "python3", "args": [worker], "handshake_timeout_ms": 5000,
        "exports": {"context": {"scope.context": {}}, "context_provider": {"scope.search": {}}}
    }))?;
    let binding = ProcessComponentBinding::new(
        "scope-probe",
        [
            ProcessExportBinding::new("context", "scope.context", CONTEXT, json!({}))?,
            ProcessExportBinding::new("context_provider", "scope.search", PROVIDER, json!({}))?,
        ],
        proteus_contracts::standard_process_authority::PROCESS_CONTRACT_AUTHORITIES,
    )?;
    let launcher = ProcessComponentLauncher::new(config, binding)?;
    let connect = |slot: &str, id: &str, version: &str| {
        ProcessExportClient::connect(slot, version, launcher.export(slot, id)?, root.path(), 5000)
    };
    let original = connect("context", "scope.context", CONTEXT)?;
    let search = connect("context_provider", "scope.search", PROVIDER)?;
    let context = original.with_timeout_cap(Duration::from_secs(3));
    assert_eq!(context.target, original.target);
    assert_eq!(context.module_id(), "scope.context");
    assert_eq!(search.module_id(), "scope.search");
    assert_eq!(context.timeout, Duration::from_secs(3));
    assert!(Arc::ptr_eq(&context.broker, &search.broker));
    drop(original);
    drop(launcher);

    let initial = search.broker.snapshot()?;
    assert!(initial.pid.is_some());
    let echo = json!({"op": "echo", "value": "ok"});
    // The fixture returns a valid {pid, value} object, not an integer.
    let invalid = context.invoke::<_, u64>(BUILD, &echo).await.unwrap_err();
    assert_eq!(
        invalid.to_string(),
        r#"process component "scope-probe" export "scope.context": build returned an invalid response"#
    );
    let idle = search.broker.snapshot()?;
    assert_eq!(idle.pid, None);
    assert!(idle.generation > initial.generation);

    // Inject only the terminal, not a real timeout. The error must outlive its client.
    let terminal = context
        .decode::<Value>(BUILD, InvocationTerminal::TimedOut)
        .unwrap_err();
    drop(context);
    let failure = terminal.downcast_ref::<ProcessInvocationError>().unwrap();
    assert_eq!(
        (failure.module_id(), failure.method()),
        ("scope.context", BUILD)
    );
    assert_eq!(failure.failure(), &ProcessInvocationFailure::TimedOut);

    // The provider accepts provide, not build. Formatting a failure cannot start a worker.
    let wrong = search.invoke::<_, Value>(BUILD, &echo).await.unwrap_err();
    assert_eq!(
        wrong.to_string(),
        r#"process component "scope-probe" export "scope.search": build invocation failed"#
    );
    assert_eq!(
        wrong.downcast_ref::<ComponentBrokerError>().unwrap().kind,
        ComponentBrokerErrorKind::InvalidInput
    );
    assert_eq!(search.broker.snapshot()?, idle);
    let response = search.invoke::<_, Value>(PROVIDE, &echo).await?;
    assert_eq!(response["value"], "ok");
    let resumed = search.broker.snapshot()?;
    assert!(resumed.pid.is_some());
    assert_eq!(resumed.generation, idle.generation);
    assert_eq!(search.module_id(), "scope.search");
    Ok(())
}
