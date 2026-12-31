use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, HashMap};
#[derive(Clone, Default, Deserialize, Serialize, PartialEq)]
#[serde(default)]
pub(in crate::ui) struct Picker {
    #[serde(skip_serializing_if = "String::is_empty")]
    pub(in crate::ui) label: String,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub(in crate::ui) order: Vec<String>,
    #[serde(skip_serializing_if = "BTreeSet::is_empty")]
    pub(in crate::ui) hidden: BTreeSet<String>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub(in crate::ui) hidden_efforts: BTreeMap<String, BTreeSet<String>>,
}

// Reorder versions within each family, keeping the first-seen order of families and
// unrelated unversioned models. No integer parsing or overflow.
fn sort_versions<'a, T>(items: &mut [T], name: impl Fn(&T) -> &'a str) {
    fn parts(id: &str) -> (&str, &str) {
        let i = id.find(|c: char| c.is_ascii_digit()).unwrap_or(id.len());
        let (family, rest) = id.split_at(i);
        (
            family,
            rest.split(|c: char| c != '.' && !c.is_ascii_digit())
                .next()
                .unwrap(),
        )
    }
    fn numbers(version: &str) -> impl Iterator<Item = (usize, &str)> {
        version.split('.').filter(|n| !n.is_empty()).map(|n| {
            let n = n.trim_start_matches('0');
            (n.len(), n)
        })
    }
    if items.len() >= 128 {
        struct Newest<'a>(&'a str);

        impl Ord for Newest<'_> {
            fn cmp(&self, other: &Self) -> std::cmp::Ordering {
                numbers(other.0).cmp(numbers(self.0))
            }
        }

        impl PartialOrd for Newest<'_> {
            fn partial_cmp(&self, other: &Self) -> Option<std::cmp::Ordering> {
                Some(self.cmp(other))
            }
        }

        impl PartialEq for Newest<'_> {
            fn eq(&self, other: &Self) -> bool {
                self.cmp(other).is_eq()
            }
        }

        impl Eq for Newest<'_> {}

        // The caller already owns the catalog. Borrow the family and cache the
        // parsed key once instead of splitting and hashing both IDs per comparison.
        let mut families = HashMap::new();
        for (i, item) in items.iter().enumerate() {
            families.entry(parts(name(item)).0).or_insert(i);
        }
        items.sort_by_cached_key(|item| {
            let (family, version) = parts(name(item));
            (families[family], Newest(version))
        });
        return;
    }
    let mut families = HashMap::new();
    for (i, item) in items.iter().enumerate() {
        let (family, _) = parts(name(item));
        if !families.contains_key(family) {
            families.insert(family.to_owned(), i);
        }
    }
    items.sort_by(|a, b| {
        let (a, av) = parts(name(a));
        let (b, bv) = parts(name(b));
        families[a]
            .cmp(&families[b])
            .then_with(|| numbers(bv).cmp(numbers(av)))
    });
}

impl Picker {
    fn sort(&self, models: &mut [(&str, Vec<&str>)]) {
        self.sort_by(models, |(id, _)| *id);
    }

    pub(in crate::ui) fn sort_by<'a, T>(&self, models: &mut [T], name: impl Fn(&T) -> &'a str) {
        sort_versions(models, &name);
        if self.order.is_empty() {
            return;
        }
        let rank: HashMap<_, _> = self
            .order
            .iter()
            .enumerate()
            .map(|(i, id)| (id.as_str(), i))
            .collect();
        models.sort_by_key(|item| rank.get(name(item)).copied().unwrap_or(usize::MAX));
    }

    pub(in crate::ui) fn set_effort(&mut self, model: &str, level: &str, visible: bool) {
        let hidden = self.hidden_efforts.entry(model.to_owned()).or_default();
        if visible {
            hidden.remove(level);
        } else {
            hidden.insert(level.to_owned());
        }
        if hidden.is_empty() {
            self.hidden_efforts.remove(model);
        }
    }
}
pub(super) fn desktop(p: &Picker, rows: &mut [(&str, Vec<&str>)]) {p.sort(rows)}
