from pathlib import Path
out = []
for variant, name in [('A','a'),('B','b')]:
    root = Path(variant)/'src/ui'
    d = (root/'extensions/declarative/mod.rs').read_text()
    e = (root/'extensions/mod.rs').read_text()
    b = (root/'badges/arrange.rs').read_text()
    da = d.index('fn with_loaded')
    db = d.index('\n/// Reads the extensions',da)
    dc = d.index('pub(super) fn '+('catalog' if variant=='A' else 'with_catalog'))
    dd = d.index('\npub(super) fn find(',dc)
    ea = e.index('pub(super) fn catalog()')
    eb = e.index('\n/// Installed extension folders',ea)
    ec = e.index('/// Ids of extensions with an icon' if variant == 'A' else 'fn badge_ids_in(')
    ed = e.index('\npub(super) fn badge_place(',ec)
    ba = b.index('    let dragging = drag::current(cx)')
    bb = b.index('\n    arrangement.update',ba)
    frame=b[ba:bb].replace('drag::current(cx)', 'key')
    body = f'''
mod {name} {{
    use super::*;
    mod declarative {{
        use super::*;
        #[derive(Default)]
        struct Loaded {{ entries: Vec<&'static Installed> }}
        static LOADED: RwLock<Option<Loaded>> = RwLock::new(None);
        fn rescan() {{
            SCANS.fetch_add(1, Ordering::Relaxed);
            *LOADED.write().unwrap() = Some(Loaded::default());
        }}
        pub(super) fn install(entries: Vec<&'static Installed>) {{
            *LOADED.write().unwrap() = Some(Loaded {{ entries }});
        }}
{d[da:db]}
{d[dc:dd]}
    }}
    mod extensions {{
        use super::*;
{e[ea:eb]}
{e[ec:ed]}
    }}
    pub(super) fn install(entries: Vec<&'static Installed>) {{ declarative::install(entries); }}
    pub(super) fn catalog() -> Vec<&'static Installed> {{ extensions::catalog() }}
    pub(super) fn ids() -> Vec<&'static str> {{ extensions::badge_ids() }}
    pub(super) fn dragged(key: Option<&str>) -> Option<&'static str> {{
{frame}
        dragging
    }}
}}
'''
    out.append(body)
Path('exact.rs').write_text(''.join(out))
