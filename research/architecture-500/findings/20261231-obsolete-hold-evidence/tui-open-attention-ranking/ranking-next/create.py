from pathlib import Path
root=Path('<RESTORED_ROOT>/tui-cumulative')
file=root/'packages/cli-rs/crates/tui/src/dialogs/open.rs'
d=Path('<PHASE_ROOT>/tui-open-ranking-next')
src=file.read_text()
d.joinpath('open.before').write_text(src)
a=src.index('            // Carry attention on the ranked row')
b=src.index('                .into_iter()\n                .map(|(session, mark)|',a)
old=src[a:b]
func='''/// The store wins over recent replies and direct matches of the same ID. Both ranking paths below
/// sort by updated time themselves; the store's physical order already supplies the same stable
/// tie order as its sorted list. Do not sort every loaded row before ranking it again.
fn ranked_open_sessions<'a>(
    store: &'a opencode_store::State,
    recent: &'a [SessionInfo],
    matched: Option<&'a SessionInfo>,
    recent_only: bool,
    tabs: &HashSet<String>,
    current: Option<&str>,
) -> Vec<(&'a SessionInfo, Option<char>)> {
    let mut seen = HashSet::new();
    // Carry attention on the ranked row: resolving it walks the whole session family.
    let sessions = store
        .loaded_sessions()
        .chain(recent.iter())
        .chain(matched)
        .filter(|&session| {
            let exact = Some(&session.id) == matched.map(|matched| &matched.id);
            (exact || (session.parent_id.is_none() && session.time.archived.is_none()))
                && seen.insert(&session.id)
        })
        .map(|session| (session, attention(store, &session.id)));
    ranked_sessions(sessions, recent_only, tabs, current)
}

'''
src=src[:a]+'''            ranked_open_sessions(store, &state.sessions, matched, state.filter.trim().is_empty(), &tabs, current.as_deref())
'''.rstrip('\n')+src[b:]
src=src.replace('            let mut seen = HashSet::new();\n            let matched = state','            let matched = state',1)
src=src.replace('thread_local! {',func+'thread_local! {',1)
d.joinpath('open.new').write_text(src)
d.joinpath('rank.extract').write_text(src[src.index('/// Without a query'):src.index('thread_local! {')])
