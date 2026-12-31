/// Immutable inputs for one background provider status probe. The full
/// settings snapshot remains on the UI owner; only the exact selected config
/// and ordered plugin command/export multiplicities cross this boundary.
struct ProbeInput {
    plugins: Vec<ProbePlugin>,
    config: Option<Map<String, Value>>,
}

struct ProbePlugin {
    command: String,
    matching_exports: usize,
}

impl ProbeInput {
    fn capture(snapshot: &ConfigBuilderSnapshot, provider: &str) -> Self {
        let plugins = snapshot
            .plugins
            .iter()
            .map(|plugin| ProbePlugin {
                command: plugin.command.clone(),
                matching_exports: plugin
                    .exports
                    .iter()
                    .filter(|export| export.slot == "model" && export.id == provider)
                    .count(),
            })
            .collect();
        let config = snapshot
            .module_config
            .get("model")
            .and_then(|config| config.get(provider))
            .and_then(Value::as_object)
            .cloned();
        Self { plugins, config }
    }
}

