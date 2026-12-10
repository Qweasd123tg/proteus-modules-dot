
mod a {
    use super::*;
    mod declarative {
        use super::*;
        #[derive(Default)]
        struct Loaded { entries: Vec<&'static Installed> }
        static LOADED: RwLock<Option<Loaded>> = RwLock::new(None);
        fn rescan() {
            SCANS.fetch_add(1, Ordering::Relaxed);
            *LOADED.write().unwrap() = Some(Loaded::default());
        }
        pub(super) fn install(entries: Vec<&'static Installed>) {
            *LOADED.write().unwrap() = Some(Loaded { entries });
        }
fn with_loaded<T>(read: impl FnOnce(&Loaded) -> T) -> T {
    if let Some(loaded) = LOADED.read().unwrap().as_ref() {
        return read(loaded);
    }
    rescan();
    read(LOADED.read().unwrap().as_ref().expect("just scanned"))
}

pub(super) fn catalog() -> Vec<&'static Installed> {
    with_loaded(|loaded| loaded.entries.clone())
}

    }
    mod extensions {
        use super::*;
pub(super) fn catalog() -> Vec<&'static Installed> {
    declarative::catalog()
}

/// Ids of extensions with an icon, in catalog order.
pub(super) fn badge_ids() -> Vec<&'static str> {
    catalog()
        .iter()
        .filter(|entry| entry.manifest.surfaces.badge.is_some())
        .map(|entry| entry.id())
        .collect()
}

    }
    pub(super) fn install(entries: Vec<&'static Installed>) { declarative::install(entries); }
    pub(super) fn catalog() -> Vec<&'static Installed> { extensions::catalog() }
    pub(super) fn ids() -> Vec<&'static str> { extensions::badge_ids() }
    pub(super) fn dragged(key: Option<&str>) -> Option<&'static str> {
    let dragging = key
        .and_then(|key| key.strip_prefix("badge:"))
        .and_then(|id| {
            extensions::badge_ids()
                .into_iter()
                .find(|known| *known == id)
        });
        dragging
    }
}

mod b {
    use super::*;
    mod declarative {
        use super::*;
        #[derive(Default)]
        struct Loaded { entries: Vec<&'static Installed> }
        static LOADED: RwLock<Option<Loaded>> = RwLock::new(None);
        fn rescan() {
            SCANS.fetch_add(1, Ordering::Relaxed);
            *LOADED.write().unwrap() = Some(Loaded::default());
        }
        pub(super) fn install(entries: Vec<&'static Installed>) {
            *LOADED.write().unwrap() = Some(Loaded { entries });
        }
fn with_loaded<T>(read: impl FnOnce(&Loaded) -> T) -> T {
    if let Some(loaded) = LOADED.read().unwrap().as_ref() {
        return read(loaded);
    }
    rescan();
    read(LOADED.read().unwrap().as_ref().expect("just scanned"))
}

pub(super) fn with_catalog<T>(read: impl FnOnce(&[&'static Installed]) -> T) -> T {
    with_loaded(|loaded| read(&loaded.entries))
}

pub(super) fn catalog() -> Vec<&'static Installed> {
    with_catalog(<[_]>::to_vec)
}

    }
    mod extensions {
        use super::*;
pub(super) fn catalog() -> Vec<&'static Installed> {
    declarative::catalog()
}

fn badge_ids_in(catalog: &[&'static Installed]) -> impl Iterator<Item = &'static str> {
    catalog
        .iter()
        .filter(|entry| entry.manifest.surfaces.badge.is_some())
        .map(|entry| entry.id())
}

/// Ids of extensions with an icon, in catalog order.
pub(super) fn badge_ids() -> Vec<&'static str> {
    declarative::with_catalog(|catalog| badge_ids_in(catalog).collect())
}

/// Resolve a single dragged badge without copying either catalog.
pub(super) fn badge_id(id: &str) -> Option<&'static str> {
    declarative::with_catalog(|catalog| badge_ids_in(catalog).find(|known| *known == id))
}

    }
    pub(super) fn install(entries: Vec<&'static Installed>) { declarative::install(entries); }
    pub(super) fn catalog() -> Vec<&'static Installed> { extensions::catalog() }
    pub(super) fn ids() -> Vec<&'static str> { extensions::badge_ids() }
    pub(super) fn dragged(key: Option<&str>) -> Option<&'static str> {
    let dragging = key
        .and_then(|key| key.strip_prefix("badge:"))
        .and_then(extensions::badge_id);
        dragging
    }
}
