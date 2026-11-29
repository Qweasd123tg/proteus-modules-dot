use proteus_contracts::contracts::{
    ExecutionAttribution, PROCESS_CONTEXT_PROVIDER_CATALOG_METHOD,
    PROCESS_CONTEXT_PROVIDER_CONTRACT_VERSION, PROCESS_CONTEXT_PROVIDER_METHOD,
    ProcessContextProviderInput, ProcessContextProviderRequest, ProcessSkillCatalogInput,
};
use proteus_contracts::domain::{AgentTask, SearchQuery, new_execution_id};
use proteus_module_protocol::{
    ProcessComponentBinding, ProcessExportBinding,
    v3::{ComponentBroker, ComponentBrokerOptions, InvocationTerminal},
};
use proteus_process_host::ProcessSpec;
use serde_json::{Value, json};
use std::{fs, path::Path, time::Duration};

fn compare_inputs(worker: &str, root: &Path) -> Vec<Value> {
    let export = ProcessExportBinding::new(
        "context_provider",
        "rg_search",
        PROCESS_CONTEXT_PROVIDER_CONTRACT_VERSION,
        json!({}),
    )
    .unwrap();
    let target = export.export_ref();
    let broker = ComponentBroker::connect(
        ProcessSpec::new(worker),
        ProcessComponentBinding::new("rg-context-parity", [export]).unwrap(),
        ComponentBrokerOptions {
            handshake_timeout: Duration::from_secs(3),
            ..Default::default()
        },
    )
    .unwrap();
    let invoke = |method, params| match broker
        .invoke_blocking(&target, method, params, Duration::from_secs(6))
        .unwrap()
    {
        InvocationTerminal::Success(value) => value,
        InvocationTerminal::ModuleError(error) => json!({"error": error}),
        other => panic!("unexpected invocation terminal: {other:?}"),
    };
    let provide = |query| {
        invoke(
            PROCESS_CONTEXT_PROVIDER_METHOD,
            serde_json::to_value(ProcessContextProviderRequest {
                input: ProcessContextProviderInput {
                    provider_id: "rg_search".into(),
                    task: AgentTask::new("probe", root.into()),
                    metadata: query,
                },
                attribution: ExecutionAttribution::detached(new_execution_id()),
                skills: Default::default(),
            })
            .unwrap(),
        )
    };
    let query = |pattern, limit| {
        serde_json::to_value(
            SearchQuery::new(pattern, root.into(), limit).with_path_filters(["src/"], [".rs"]),
        )
        .unwrap()
    };
    let matched = provide(query("needle", 10));
    assert_eq!(matched["result"][0]["content"], "contains needle: café");
    assert_eq!(matched["result"][0]["path"], "src/note.rs");
    assert_eq!(matched["result"][0]["metadata"]["line"], 2);
    assert_eq!(matched["result"].as_array().unwrap().len(), 1);
    let no_matches = provide(query("missing_fixture", 10));
    assert_eq!(no_matches["result"], json!([]));
    let zero = provide(query("needle", 0));
    assert_eq!(zero["result"], json!([]));
    let bad_query = provide(json!({"text":"needle","max_results": "ten"}));
    assert!(
        bad_query["error"]["message"]
            .as_str()
            .unwrap()
            .contains("invalid search provider query")
    );
    let catalog = invoke(
        PROCESS_CONTEXT_PROVIDER_CATALOG_METHOD,
        serde_json::to_value(ProcessSkillCatalogInput {
            cwd: root.into(),
            skills: Default::default(),
        })
        .unwrap(),
    );
    assert_eq!(catalog, json!({"result": null}));
    vec![matched, no_matches, zero, bad_query, catalog]
}

fn main() {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    assert_eq!(
        args.len(),
        3,
        "usage: probe rg-stock rg-typed fixture-directory"
    );
    let workspace = Path::new(&args[2]);
    fs::create_dir_all(workspace.join("src")).unwrap();
    fs::write(
        workspace.join("src/note.rs"),
        "first\ncontains needle: café\n",
    )
    .unwrap();
    fs::write(
        workspace.join("README.md"),
        "needle outside accepted path\n",
    )
    .unwrap();
    let old = compare_inputs(&args[0], workspace);
    let new = compare_inputs(&args[1], workspace);
    assert_eq!(old, new);
    println!("{}", serde_json::to_string(&old).unwrap());
}
