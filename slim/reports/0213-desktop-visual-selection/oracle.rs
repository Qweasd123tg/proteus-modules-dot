//! Isolated Unix unit gate; no GUI, no installed settings.
#![allow(unused_imports, dead_code)]

mod order;
mod visual_config;
mod declarative {
    pub mod badge_place;
}
mod conversations;
mod preferences;

// Unrelated inactive device preferences are placeholders in this fixture only.
mod catalog {
    pub type Preferences = ();
}
mod recent {
    pub type RecentWorkspaces = ();
}
mod sessions {
    pub type SessionMarks = ();
}
mod shortcuts {
    pub type Shortcuts = ();
}
mod tabs {
    pub type ChatSpaces = ();
    pub type TabLayout = ();
}

use preferences::VisualConfigRegistry;
use std::{fmt::Write as _, fs, path::Path};
use visual_config::{SelectionOrigin as Origin, WindowSelection};

#[test]
fn selection_origins_keep_their_serde_spelling() {
    for (origin, name) in [
        (Origin::Default, "default"),
        (Origin::Binding, "binding"),
        (Origin::Manual, "manual"),
    ] {
        let encoded = serde_json::to_string(&origin).unwrap();
        assert_eq!(encoded, format!("\"{name}\""));
        assert_eq!(serde_json::from_str::<Origin>(&encoded).unwrap(), origin);
    }
}

#[test]
fn source_matrix() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("matrix");
    fs::create_dir_all(&root).unwrap();
    let agent = root.join("agent.toml");
    let other = root.join("other.toml");
    let missing_agent = root.join("missing-agent.toml");
    let default = root.join("common.toml");
    let bound = root.join("Привязка.json");
    let missing = root.join("missing-visual.json");
    for path in [&agent, &other, &default, &bound] {
        fs::write(path, if path == &bound { "{}" } else { "" }).unwrap();
    }
    let mut out = String::new();
    let mut outcomes = [0_usize; 4];
    for default_choice in [None, Some(&default), Some(&missing)] {
        for binding in [None, Some(&bound), Some(&missing)] {
            let mut registry = VisualConfigRegistry::default();
            registry.default_config = default_choice.cloned();
            if let Some(binding) = binding {
                registry.bindings.insert(agent.clone(), binding.clone());
            }
            let original = registry.clone();
            writeln!(out, "{}", serde_json::to_string(&registry).unwrap()).unwrap();
            for selected in [None, Some(&agent), Some(&other), Some(&missing_agent)] {
                let prefer_binding = selected == Some(&agent) && binding.is_some();
                let expected_path = if prefer_binding {
                    binding
                } else {
                    default_choice
                };
                let unavailable =
                    selected == Some(&missing_agent) || expected_path == Some(&missing);
                let auto = WindowSelection {
                    path: expected_path.cloned(),
                    origin: if prefer_binding {
                        Origin::Binding
                    } else {
                        Origin::Default
                    },
                };
                let selected_path = selected.map(|v| v.as_path());
                let resolution = registry.resolve(selected_path);
                let err = if unavailable {
                    Some(format!("{:#}", resolution.unwrap_err()))
                } else {
                    assert_eq!(resolution.unwrap(), auto);
                    None
                };
                for origin in [Origin::Default, Origin::Binding, Origin::Manual] {
                    for path in [None, Some(&default), Some(&bound)] {
                        let prior = WindowSelection {
                            path: path.cloned(),
                            origin,
                        };
                        let mut current = prior.clone();
                        let result = current
                            .apply_agent_binding(&registry, selected_path)
                            .map_err(|e| format!("{e:#}"));
                        if origin == Origin::Manual {
                            assert_eq!(result, Ok(false));
                            assert_eq!(current, prior);
                            outcomes[0] += 1;
                        } else if let Some(ref failure) = err {
                            assert_eq!(result, Err(failure.clone()));
                            assert_eq!(current, prior);
                            outcomes[1] += 1;
                        } else {
                            let changed = prior != auto;
                            assert_eq!(result, Ok(changed));
                            assert_eq!(current, auto);
                            outcomes[if changed { 2 } else { 3 }] += 1;
                        }
                        assert_eq!(registry, original);
                        writeln!(out, "{selected:?} {prior:?} {result:?} {current:?}").unwrap();
                    }
                }
            }
        }
    }
    assert_eq!(outcomes, [108, 114, 85, 17]);
    fs::write(
        "trace.txt",
        out.replace(root.to_str().unwrap(), "<fixture>"),
    )
    .unwrap();
}
