use super::*;
use crate::contracts::{ProcessToolOwner, ToolSource};
use crate::domain::{ModelRef, ModuleKind, PermissionMode, ToolSafety, ToolSpec};
use serde_json::json;
use std::collections::BTreeSet;

fn plan(case: usize) -> AssemblyPlan {
    let enabled = match case % 4 {
        0 => vec![],
        1 => vec!["same", "absent", "absent"],
        2 => vec!["absent", "дуб|ль", "☃", "A", "active", "missing"],
        _ => vec!["same", "☃", "Z", "active"],
    }
    .into_iter()
    .map(String::from)
    .collect::<Vec<_>>();
    let config = AppConfig {
        tools: ToolsConfig {
            enabled: enabled.clone(),
            ..Default::default()
        },
    };
    let mut catalog_entries = vec![];
    for (id, kind) in [
        ("do", ModuleKind::Workflow),
        ("ctx", ModuleKind::Context),
        ("h1", ModuleKind::Hook),
        ("h2", ModuleKind::Hook),
    ] {
        catalog_entries.push(ModuleCatalogEntrySummary {
            slot: kind.as_str().into(),
            id: id.into(),
            manifest: ModuleManifest::process(id, kind, "v3", &["process"]),
        });
    }
    catalog_entries.sort_by(|a, b| (&a.slot, &a.id).cmp(&(&b.slot, &b.id)));
    AssemblyPlan {
        schema_version: ASSEMBLY_PLAN_SCHEMA_VERSION,
        profile: format!("profilé-{case}"),
        cwd: "/fixture/чат".into(),
        config_path: Some("test.toml".into()),
        config_files: vec!["more.json".into()],
        permission_mode: PermissionMode::Normal,
        model: Some(AssemblyModelPlan {
            profile_id: "profile".into(),
            provider: "a".into(),
            name: "configured".into(),
            stream: true,
        }),
        slots: vec![],
        hooks: if case & 4 == 0 {
            vec![]
        } else {
            vec!["h2".into(), "h1".into()]
        },
        components: vec![],
        tools: AssemblyToolsPlan {
            requested: enabled,
            mcp_servers: vec![],
            agent_control_surface: "none".into(),
        },
        checks: vec![AssemblyCheck::warning("fixture", "check warning")],
        catalog_entries,
        active_modules: BTreeMap::from([
            ("workflow".into(), "do".into()),
            ("missing".into(), "orphan".into()),
        ]),
        config: config.into(),
    }
}

fn entries(case: usize) -> Vec<(ToolSource, ToolSpec)> {
    let sources = [
        ToolSource::builtin("ordinary"),
        ToolSource::ProviderHosted {
            provider: "provider".into(),
        },
        ToolSource::Mcp {
            server: "local".into(),
        },
        ToolSource::Process {
            owner: ProcessToolOwner {
                component_id: "pack".into(),
                module_id: "tools".into(),
            },
        },
        ToolSource::Dynamic {
            origin: "adhoc".into(),
        },
        ToolSource::builtin("agent-control-task"),
        ToolSource::builtin("agent-control-collaboration"),
    ];
    let mut rows = vec![];
    for (index, source) in sources.into_iter().enumerate() {
        if case & (1 << index) == 0 {
            continue;
        }
        let name = if case & 128 == 0 {
            "same"
        } else {
            ["Z", "A", "same", "☃", "дуб|ль", "active", "same"][index]
        };
        let safety = match index % 5 {
            0 => ToolSafety::ReadOnly,
            1 => ToolSafety::WritesFiles,
            2 => ToolSafety::RunsCommands,
            3 => ToolSafety::Network,
            _ => ToolSafety::Dangerous,
        };
        let spec = ToolSpec::new(
            name,
            format!("item {index}"),
            json!({"n":index,"text":"# |"}),
            safety,
        );
        if index % 3 == 0 {
            rows.push((source.clone(), spec.clone()));
        }
        rows.push((source, spec));
    }
    if case & 16 != 0 {
        rows.reverse();
    }
    rows
}
fn trace(kind: &str, case: usize, s: &TopologySnapshot) {
    let bytes = serde_json::to_vec(s).unwrap();
    let back: TopologySnapshot = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(&back, s);
    let outputs = [
        render_topology_table(s),
        render_topology_markdown(s),
        render_topology_runtime_path(s),
        render_topology_runtime_mermaid(s),
        render_topology_map(s),
        render_topology_mermaid(s),
    ];
    if kind == "external" {
        assert!(outputs[4].contains("enabled but not registered"));
        assert!(outputs[4].contains("provided but disabled"));
        assert!(outputs[4].contains("unregistered_tool"));
        assert!(outputs[4].contains("snapshot warning"));
        assert!(outputs[5].contains("sg_disabled"));
        assert!(outputs[5].contains(" tooldisabled\n"));
        assert_eq!(
            outputs[5].contains("subgraph sg_registry"),
            s.tools.iter().any(|t| t.registered)
        );
    }
    println!(
        "TRACE {kind}/{case} {} {}",
        String::from_utf8(bytes).unwrap(),
        serde_json::to_string(&outputs).unwrap()
    );
}

#[test]
fn production_paths() {
    for case in 0..256 {
        let p = plan(case);
        let tools = entries(case);
        let epoch = ModuleEpoch::initial().next();
        let mode = [
            PermissionMode::Normal,
            PermissionMode::Plan,
            PermissionMode::FullAccess,
            PermissionMode::Auto,
        ][case % 4];
        let cli = build_topology_snapshot(TopologyBuildInput {
            plan: &p,
            tools: &tools,
            module_epoch: epoch,
            permission_mode: mode,
            extra_warnings: vec![TopologyWarning::error("listing warning")],
        });
        let owned = topology::build_owned_topology_snapshot(
            &p,
            tools.clone(),
            epoch,
            mode,
            Some(ModelRef::new(
                if case & 32 == 0 { "a" } else { "b" },
                "live",
            )),
        );
        assert_eq!(cli.tools, owned.tools);
        assert_eq!(cli.edges, owned.edges);
        assert_eq!(cli.tools.len(), tools.len());
        assert_eq!(cli.warnings[1].message, "listing warning");
        assert_eq!(owned.warnings[0].message, "check warning");
        assert_eq!(owned.warnings[1..], cli.warnings[2..]);
        let missing = p
            .config()
            .tools
            .enabled
            .iter()
            .filter(|name| !tools.iter().any(|(_, t)| &t.name == *name))
            .collect::<BTreeSet<_>>();
        let expected = missing
            .iter()
            .map(|name| {
                TopologyWarning::warn(format!(
                    "tools.enabled contains {name}, but no registered tool provides it"
                ))
            })
            .collect::<Vec<_>>();
        assert_eq!(owned.warnings[1..], expected);
        assert!(cli.tools.iter().all(|t| t.registered));
        assert!(cli.edges.iter().all(|e| e.kind != "unregistered_tool"));
        let mut expected_edges = vec![];
        let mut rows = tools.iter().collect::<Vec<_>>();
        rows.sort_by_key(|(_, t)| &t.name);
        for (src, spec) in rows {
            let enabled = p.config().tools.enabled.contains(&spec.name)
                || matches!(
                    src,
                    ToolSource::ProviderHosted { .. } | ToolSource::Mcp { .. }
                )
                || matches!(src,ToolSource::Builtin{provider} if provider.starts_with("agent-control-"));
            let name = format!("tool:{}", spec.name);
            if enabled {
                expected_edges.push(("config", name.clone(), "enables", "enabled"));
            }
            expected_edges.push((
                "tools",
                name,
                "registered_tool",
                if enabled { "enabled" } else { "registered" },
            ));
        }
        expected_edges.sort_by(|a, b| (&a.0, &a.1, &a.2).cmp(&(&b.0, &b.1, &b.2)));
        expected_edges.dedup();
        let actual = owned
            .edges
            .iter()
            .filter(|e| matches!(e.kind.as_str(), "enables" | "registered_tool"))
            .map(|e| {
                (
                    e.from.as_str(),
                    e.to.clone(),
                    e.kind.as_str(),
                    e.label.as_deref().unwrap(),
                )
            })
            .collect::<Vec<_>>();
        assert_eq!(actual, expected_edges);
        trace("cli", case, &cli);
        trace("runtime", case, &owned);
    }
}

#[test]
fn external_snapshots() {
    for case in 0..128 {
        let mut s = TopologySnapshot {
            profile: format!("external {case}"),
            warnings: vec![TopologyWarning::warn("snapshot warning")],
            ..Default::default()
        };
        for i in 0..9 {
            let enabled = i % 2 == 0;
            let registered = i >= 2 && case & (1 << (i - 2)) != 0;
            let name = if case % 3 == 0 {
                "same".into()
            } else {
                format!("id-{i} #&")
            };
            s.tools.push(ToolTopology {
                name: name.clone(),
                enabled,
                registered,
                ..Default::default()
            });
            let label = match (registered, enabled) {
                (false, false) => "provided but disabled",
                (false, true) => "enabled but not registered",
                (true, false) => "registered",
                _ => "enabled",
            };
            let edge = if registered {
                ("tools".into(), format!("tool:{name}"), "registered_tool")
            } else {
                (format!("tool:{name}"), "tools".into(), "unregistered_tool")
            };
            s.edges.push(TopologyEdge {
                from: edge.0,
                to: edge.1,
                kind: edge.2.into(),
                label: Some(label.into()),
            });
        }
        trace("external", case, &s);
    }
}
