// Isolated headless Desktop source fixture; no GPUI or synthetic model resolver.
#![allow(dead_code, unused_imports)]
mod settings;

use proteus_contracts::app_protocol::config_builder::{
    ConfigBuilderModelPreset, ConfigBuilderModelRole, ConfigBuilderModule,
    ConfigBuilderModuleSelection, ConfigBuilderPluginExport, ConfigBuilderSlot,
    ConfigBuilderSnapshot,
};
use settings::{
    Draft,
    catalog::{CONTEXT_PROVIDER_SLOT, HOOK_SLOT, MODEL_SLOT, TOOL_SLOT, export_selected},
    models::{ModelTarget, model_problems},
};

include!("badge.rs"); // verbatim export_badge plus its existing, GPUI-free test

fn preset(provider: &str, model: &str) -> ConfigBuilderModelPreset {
    ConfigBuilderModelPreset {
        provider: provider.into(),
        model: model.into(),
        ..Default::default()
    }
}

fn module(id: &str, active: bool) -> ConfigBuilderModule {
    ConfigBuilderModule {
        id: id.into(),
        slot: MODEL_SLOT.into(),
        active,
        ..Default::default()
    }
}

fn row(slot: &str, id: &str, active: bool) -> ConfigBuilderPluginExport {
    ConfigBuilderPluginExport {
        slot: slot.into(),
        id: id.into(),
        active,
        description: None,
        config_schema: None,
    }
}

#[test]
fn root_overlay_and_first_active_are_different_authorities() {
    // Explicit expectations: do not calculate these with the resolver under test.
    let roots = [
        (None, None),
        (Some("dangling"), None),
        (Some("root"), Some("local")),
        (Some("draft"), Some("other")),
        (Some("orphan"), Some("missing")),
        (Some("blank-id"), Some("blank")),
        (Some("blank-provider"), Some("")),
        (Some(""), Some("unicode/Ю")),
        (Some("worker"), Some("choice")),
    ];
    let catalogs: &[(&[(&str, bool)], Option<&str>)] = &[
        (&[], None),
        (&[("server", false)], None),
        (&[("server", true)], Some("server")),
        (&[("server", false), ("next", true)], Some("next")),
        (&[("server", true), ("next", true)], Some("server")),
        (&[("next", true), ("server", true)], Some("next")),
        (&[("server", false), ("server", true)], Some("server")),
        (&[("", true), ("server", true)], Some("")),
    ];
    let ids = [
        "root",
        "draft",
        "worker",
        "local",
        "other",
        "missing",
        "blank",
        "",
        "unicode/Ю",
        "choice",
        "server",
        "next",
        "generic",
        "persisted",
        "child",
        "exact-id",
    ];
    let mut observations = 0;
    for &(modules, fallback) in catalogs {
        for writable in [false, true] {
            for editable in [false, true] {
                for overlay in [false, true] {
                    let snapshot = ConfigBuilderSnapshot {
                        model_modules: modules.iter().map(|&(id, on)| module(id, on)).collect(),
                        active_modules: vec![ConfigBuilderModuleSelection {
                            slot: MODEL_SLOT.into(),
                            id: "generic".into(),
                        }],
                        writable,
                        model_writable: writable,
                        models_writable: writable,
                        model: Some("root".into()),
                        models: [
                            ("root", preset("persisted", "exact-id")),
                            ("orphan", preset("missing", "exact-id")),
                            ("blank-id", preset("blank", "")),
                            ("blank-provider", preset("", "exact-id")),
                            ("", preset("unicode/Ю", "exact-id")),
                            ("worker", preset("choice", "exact-id")),
                            ("role", preset("child", "exact-id")),
                        ]
                        .into_iter()
                        .map(|(key, val)| (key.to_owned(), val))
                        .collect(),
                        model_roles: vec![ConfigBuilderModelRole {
                            name: "helper".into(),
                            model: Some("role".into()),
                            editable,
                            ..Default::default()
                        }],
                        ..Default::default()
                    };
                    for (alias, wanted) in roots {
                        let mut draft = Draft::from_snapshot(&snapshot);
                        if overlay {
                            draft.models.get_mut("root").unwrap().provider = "local".into();
                            draft
                                .models
                                .insert("draft".into(), preset("other", "exact-id"));
                        }
                        ModelTarget::Root.set_choice(&mut draft, alias.map(str::to_owned));
                        let resolved = match (overlay, alias) {
                            (false, Some("root")) => Some("persisted"),
                            (false, Some("draft")) => None,
                            _ => wanted,
                        };
                        assert_eq!(draft.role_models.contains_key("helper"), editable);
                        assert_eq!(
                            draft
                                .model_for_role(&snapshot.model_roles[0])
                                .unwrap()
                                .provider,
                            "child"
                        );
                        for id in ids {
                            for active in [false, true] {
                                let export = row(MODEL_SLOT, id, active);
                                let expected = resolved.or(fallback) == Some(id);
                                assert_eq!(
                                    export_selected(&snapshot, &draft, &export),
                                    expected,
                                    "{alias:?} {modules:?} {overlay} {id:?} {active}"
                                );
                                assert_eq!(
                                    export_badge(&snapshot, &draft, &export),
                                    expected.then_some("выбран")
                                );
                                observations += 1;
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!(observations, 18_432);
    println!("model rows {observations}");
}

#[test]
fn a_lost_overlay_during_registration_falls_back_but_still_reports_the_bad_alias() {
    let mut snapshot = ConfigBuilderSnapshot {
        writable: true,
        model_writable: true,
        models_writable: true,
        model: Some("saved".into()),
        models: [
            ("saved".into(), preset("saved-provider", "A")),
            ("retired".into(), preset("past-provider", "B")),
        ]
        .into_iter()
        .collect(),
        model_modules: vec![module("server", true), module("saved-provider", false)],
        ..Default::default()
    };
    let initial = Draft::from_snapshot(&snapshot);
    let mut pending = initial.clone();
    ModelTarget::Root.set_choice(&mut pending, Some("retired".into()));
    snapshot.models.remove("retired");
    let accepted = Draft::from_snapshot(&snapshot);
    pending.rebase_registration(&initial, &accepted);
    assert_eq!(pending.model.as_deref(), Some("retired"));
    assert_eq!(model_problems(&pending, &snapshot).len(), 1);
    assert_eq!(
        export_badge(&snapshot, &pending, &row(MODEL_SLOT, "server", false)),
        Some("выбран")
    );
    assert_eq!(
        export_badge(
            &snapshot,
            &pending,
            &row(MODEL_SLOT, "saved-provider", true)
        ),
        None
    );
    assert_eq!(
        export_badge(
            &snapshot,
            &accepted,
            &row(MODEL_SLOT, "saved-provider", false)
        ),
        Some("выбран")
    );
    assert_eq!(
        pending.changes(&accepted).model,
        Some(Some("retired".into()))
    );
}

#[test]
fn other_slots_keep_their_own_authority() {
    let snap = ConfigBuilderSnapshot {
        slots: vec![ConfigBuilderSlot {
            id: "future".into(),
            active_module: Some("selected".into()),
            ..Default::default()
        }],
        ..Default::default()
    };
    let mut draft = Draft::from_snapshot(&snap);
    draft.set_module("workflow", "selected");
    draft.set_hook("selected", true);
    let mut rows = 0;
    for (slot, label) in [
        (CONTEXT_PROVIDER_SLOT, "подключён"),
        (TOOL_SLOT, "выбран"),
        (HOOK_SLOT, "выбран"),
        ("workflow", "выбран"),
        ("future", "выбран"),
        ("missing", "выбран"),
    ] {
        for id in ["selected", "different"] {
            for active in [false, true] {
                let expected = match slot {
                    CONTEXT_PROVIDER_SLOT | TOOL_SLOT => active,
                    "missing" => false,
                    _ => id == "selected",
                };
                assert_eq!(
                    export_badge(&snap, &draft, &row(slot, id, active)),
                    expected.then_some(label)
                );
                rows += 1;
            }
        }
    }
    assert_eq!(rows, 24);
    println!("other slot rows {rows}");
}
