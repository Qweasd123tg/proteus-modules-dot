
#[cfg(test)]
mod concrete_provider_probe {
    use super::*;
    use crate::{
        contracts::{CancellationToken, ExecutionAttribution, ExecutionScope, PROCESS_CONTEXT_PROVIDER_CONTRACT_VERSION},
        domain::{AgentTask, SkillRuntimeSettings},
        process_adapters::{ProcessComponentConfig, ProcessComponentLauncher},
    };
    use proteus_module_protocol::ProcessExportBinding;
    use serde_json::json;

    #[tokio::test]
    async fn builder_and_addon_catalog_use_the_same_shipping_provider_contract() {
        let work = tempfile::tempdir().unwrap();
        let path = work.path();
        std::fs::create_dir(path.join(".git")).unwrap();
        let skill = path.join(".proteus/skills/fixture-review");
        std::fs::create_dir_all(&skill).unwrap();
        std::fs::write(skill.join("SKILL.md"),
            "---\nname: fixture-review\ndescription: Inspect & тест\n---\n\nFixture.\n").unwrap();
        let launch = |slot: &str, module: &str, contract: &str, fixture: &str, settings: Value, name: &str| {
            let command = std::env::var(fixture).unwrap();
            let config: ProcessComponentConfig = serde_json::from_value(json!({
                "command": command, "exports": { (slot): { (module): {} } }
            })).unwrap();
            let binding = ProcessExportBinding::new(slot, module, contract, settings).unwrap();
            ProcessComponentLauncher::new(name, config, vec![binding])
                .unwrap().export(slot, module).unwrap()
        };
        let provider = |disabled: bool| {
            let settings: SkillRuntimeSettings = serde_json::from_value(json!({
                "disabled": if disabled { vec!["fixture-review"] } else { vec![] }, "packages": []
            })).unwrap();
            Arc::new(ProcessContextProvider::new(launch(
                "context_provider", "skills", PROCESS_CONTEXT_PROVIDER_CONTRACT_VERSION,
                "PROTEUS_PROBE_SKILL_PACK", json!({}),
                if disabled { "skills-disabled" } else { "skills-first" },
            ), path, settings).unwrap())
        };
        let first = provider(false);
        let second = provider(true);
        let builder = ProcessContextBuilder::new(launch(
            "context", "simple", PROCESS_CONTEXT_CONTRACT_VERSION, "PROTEUS_PROBE_CONTEXT_PACK",
            json!({"memory_provider":"skills","search_provider":"unknown","max_search_results":1}),
            "context-probe",
        ), path, vec![("skills".into(), first.clone()), ("skills".into(), second.clone())]).unwrap();
        let scope = ExecutionScope::fresh(CancellationToken::new());
        let attribution = ExecutionAttribution::detached(scope.execution_id);
        let result = builder.build(ContextBuildInput::new(
            AgentTask::new("проверка", path.into()), scope, attribution,
        )).await.unwrap();
        assert_eq!(result.chunks.len(), 3);
        assert_eq!(result.chunks[0].content, "проверка");
        assert!(result.chunks[1].content.contains("<name>fixture-review</name>"));
        assert!(result.chunks[2].content.contains("unknown context provider: unknown"));
        for (provider, enabled) in [(first, true), (second, false)] {
            let catalog = provider.skill_catalog(path).await.unwrap().unwrap();
            let skill = catalog.skills.iter().find(|skill| skill.id == "fixture-review").unwrap();
            assert_eq!(skill.enabled, enabled);
        }
    }
}
