use super::ProviderPicker;
use std::collections::BTreeMap;
slotmap::new_key_type! { pub struct WindowId; }
#[derive(Default)]
pub(super) struct Policy {
    pub(super) revision: u64,
    window: Option<WindowId>,
    providers: BTreeMap<String, ProviderPicker>,
    default: ProviderPicker,
}

impl Policy {
    pub(super) fn get(&self, provider: &str) -> &ProviderPicker {
        self.providers.get(provider).unwrap_or(&self.default)
    }
    pub(super) fn has_hidden(&self) -> bool {
        self.providers.values().any(|p| !p.hidden.is_empty())
    }
    pub(super) fn blocks(&self, active: Option<(&str, &str)>) -> bool {
        active.is_some_and(|(id, name)| self.get(id).hidden.contains(name))
    }
    pub(super) fn fixture(id: &str, value: serde_json::Value) -> Self {
        let mut policy = Self::default();
        policy
            .providers
            .insert(id.to_owned(), serde_json::from_value(value).unwrap());
        policy
    }
}
