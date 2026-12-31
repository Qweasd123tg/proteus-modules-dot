//! The phone receives only choices that Core currently exposes to this chat.
//! Never forward the profile, credentials, permission controls or provider JSON.
use super::picker::Policy;
use proteus_contracts::app_protocol::{
    config::{ConfigSummary, ModelOption},
    settings::{SessionSettingChoice, SessionSettingControl, SessionSettingUpdate},
};
use proteus_remote::{Error, Setting, SettingChoice};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

// Stable across catalog reordering and bounded by the transport's 4096-byte
// choice limit even for long IDs. Never interpret a client value as a route.
fn route_id(route: &ModelOption) -> String {
    let hash = Sha256::new()
        .chain_update((route.provider.len() as u64).to_be_bytes())
        .chain_update(&route.provider)
        .chain_update(&route.name)
        .finalize();
    format!("route:{hash:x}")
}

/// The session select can be newer than the model stored in the profile.
fn active(config: &ConfigSummary) -> Option<(&str, &str)> {
    let model = config.model.as_ref()?;
    let selected = config
        .session_settings
        .iter()
        .find_map(|row| match &row.control {
            SessionSettingControl::Select { value, .. }
                if row.id == "model" && !value.is_empty() =>
            {
                Some(value.as_str())
            }
            _ => None,
        });
    Some((&model.provider, selected.unwrap_or(&model.name)))
}

fn effort_id(value: &str) -> &str {
    value.strip_prefix("effort:").unwrap_or(value)
}

struct Offer<'a> {
    name: &'a str,
    route: Option<&'a ModelOption>,
    label: &'a str,
    description: &'a Option<String>,
}

struct Group<'a> {
    provider: &'a str,
    title: &'a str,
    models: Vec<Offer<'a>>,
}

/// Core decides which routes can be offered. Only the dedicated provider editor
/// may see user-hidden rows. Never fall back to a legacy select after filtering.
struct Menu<'a> {
    config: &'a ConfigSummary,
    policy: &'a Policy,
    active: Option<(&'a str, &'a str)>,
    groups: Vec<Group<'a>>,
}

impl<'a> Menu<'a> {
    fn new(config: &'a ConfigSummary, policy: &'a Policy) -> Self {
        let active = active(config);
        let mut groups: BTreeMap<&str, Vec<Offer>> = BTreeMap::new();
        let mut seen = BTreeSet::new();
        for route in &config.model_options {
            let key = (route.provider.as_str(), route.name.as_str());
            if key.0.is_empty()
                || key.1.is_empty()
                || (route.hidden && active != Some(key))
                || !seen.insert(key)
            {
                continue;
            }
            groups.entry(key.0).or_default().push(Offer {
                name: key.1,
                route: Some(route),
                label: if route.label.is_empty() {
                    key.1
                } else {
                    &route.label
                },
                description: &route.description,
            });
        }
        if config.model_options.is_empty()
            && let Some((_, choices)) = select(config, "model")
        {
            let provider = active.map_or("", |(id, _)| id);
            for option in choices {
                if !option.value.is_empty() && seen.insert((provider, &option.value)) {
                    groups.entry(provider).or_default().push(Offer {
                        name: &option.value,
                        route: None,
                        label: &option.name,
                        description: &option.description,
                    });
                }
            }
        }
        let mut groups: Vec<_> = groups
            .into_iter()
            .map(|(provider, mut models)| {
                let prefs = policy.get(provider);
                prefs.sort_by(&mut models, |m| m.name);
                let title = if !prefs.label.trim().is_empty() {
                    prefs.label.as_str()
                } else {
                    match provider {
                        "openai_codex" => "ChatGPT",
                        "opencode" => "OpenCode",
                        id => id,
                    }
                };
                Group {
                    provider,
                    title,
                    models,
                }
            })
            .collect();
        groups.sort_by_key(|g| g.title);
        // A title shared by two providers must not merge their rows.
        let ids: BTreeSet<_> = groups.iter().map(|g| g.provider).collect();
        let mut names = BTreeSet::new();
        let mut duplicates = BTreeSet::new();
        for g in &groups {
            if !names.insert(g.title) {
                duplicates.insert(g.title);
            }
        }
        for g in &mut groups {
            if duplicates.contains(g.title) || (g.title != g.provider && ids.contains(g.title)) {
                g.title = g.provider;
            }
        }
        Self {
            config,
            policy,
            active,
            groups,
        }
    }

    fn blocked(&self) -> bool {
        self.policy.blocks(self.active)
    }

    fn visible(&self) -> impl Iterator<Item = (&Group<'a>, &Offer<'a>)> {
        self.groups.iter().flat_map(|g| {
            let hidden = &self.policy.get(g.provider).hidden;
            g.models
                .iter()
                .filter(move |m| !hidden.contains(m.name))
                .map(move |m| (g, m))
        })
    }

    fn settings(&self) -> Vec<Setting> {
        let mut result = Vec::new();
        let mut value = String::new();
        let mut options = Vec::new();
        let legacy = select(self.config, "model").map(|(value, _)| value);
        for (group, model) in self.visible() {
            let token = model.route.map_or_else(|| model.name.to_owned(), route_id);
            if self.active == Some((group.provider, model.name))
                || model.route.is_none() && legacy == Some(model.name)
            {
                value.clone_from(&token);
            }
            options.push(SettingChoice {
                value: token,
                name: model.label.to_owned(),
                description: model.description.clone(),
                group: (!group.title.is_empty()).then(|| group.title.to_owned()),
            });
        }
        if !options.is_empty() {
            result.push(Setting {
                id: "model".into(),
                name: "Модель".into(),
                value,
                options,
            });
        }
        if !self.blocked()
            && let Some((selected, _)) = select(self.config, "reasoning_effort")
        {
            let options: Vec<_> = offered_efforts(self.config, self.policy, self.active)
                .map(|option| SettingChoice {
                    name: option.name.clone(),
                    group: None,
                    value: option.value.clone(),
                    description: option.description.clone(),
                })
                .collect();
            if !options.is_empty() {
                let value = if options.iter().any(|c| c.value == selected) {
                    selected.to_owned()
                } else {
                    String::new()
                };
                result.push(Setting {
                    id: "reasoning_effort".into(),
                    name: "Рассуждения".into(),
                    value,
                    options,
                });
            }
        }
        result
    }

}

// Effort choices are owned by the active session select and window policy,
// not by the (potentially much larger) catalog used to present model groups.
fn offered_efforts<'a>(
    config: &'a ConfigSummary,
    policy: &'a Policy,
    active: Option<(&'a str, &'a str)>,
) -> impl Iterator<Item = &'a SessionSettingChoice> {
    let hidden = active.and_then(|(id, name)| policy.get(id).hidden_efforts.get(name));
    let mut seen = BTreeSet::new();
    select(config, "reasoning_effort")
        .into_iter()
        .flat_map(|(_, choices)| choices)
        .filter(move |item| {
            // Core uses this sentinel for an unset preference. Desktop
            // displays it as a missing selection, never as a slider step.
            item.value != "_default"
                && !hidden.is_some_and(|set| set.contains(effort_id(&item.value)))
                && seen.insert(item.value.as_str())
        })
}

fn update_option(
    config: &ConfigSummary,
    policy: &Policy,
    id: String,
    value: String,
) -> Result<SessionSettingUpdate, Error> {
    if config
        .activity
        .as_ref()
        .is_some_and(|a| a.running_runs != 0)
    {
        return Err(Error::Busy);
    }
    let value = match id.as_str() {
        "model" => {
            let menu = Menu::new(config, policy);
            let (_, model) = menu
                .visible()
                .find(|(_, m)| match m.route {
                    Some(route) => route_id(route) == value,
                    None => m.name == value,
                })
                .ok_or(Error::Stale)?;
            match model.route {
                Some(route) => {
                    serde_json::json!({"provider":route.provider,"model":route.name})
                }
                None => value.into(),
            }
        }
        "reasoning_effort" => {
            let active = active(config);
            if policy.blocks(active)
                || !offered_efforts(config, policy, active).any(|item| item.value == value)
            {
                return Err(Error::Stale);
            }
            value.into()
        }
        _ => return Err(Error::Stale),
    };
    Ok(SessionSettingUpdate { id, value })
}

fn select<'a>(
    config: &'a ConfigSummary,
    key: &str,
) -> Option<(&'a str, &'a [SessionSettingChoice])> {
    config
        .session_settings
        .iter()
        .find_map(|row| match &row.control {
            SessionSettingControl::Select { value, options } if row.id == key => {
                Some((value.as_str(), options.as_slice()))
            }
            _ => None,
        })
}


#[inline(never)]
pub(super) fn bench_update(config: &ConfigSummary, policy: &Policy, id: &str, value: &str) -> Result<SessionSettingUpdate, Error> {
    update_option(config, policy, id.to_owned(), value.to_owned())
}

#[inline(never)]
pub(super) fn bench_settings(config: &ConfigSummary, policy: &Policy) -> Vec<Setting> {
    Menu::new(config, policy).settings()
}
