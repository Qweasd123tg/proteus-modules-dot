from pathlib import Path
import subprocess
d=Path('<PHASE_ROOT>/tui-open-ranking-next');r=Path('<RESTORED_ROOT>/tui-current-ce0f')
rel='packages/cli-rs/crates/tui/src/dialogs/open.rs'
src=subprocess.check_output(['git','-C',str(r),'show',f'HEAD:{rel}']).decode()
assert src==(r/rel).read_text()
d.joinpath('open.actual').write_text(src)
func="""/// Loaded session records are already unique. Only replies need a duplicate
/// table, so the recent picker doesn't build another index of every loaded ID.
/// A cached row shadows a reply only if that cached row itself qualifies.
fn open_session_rows<'a>(
    store: &'a opencode_store::State,
    recent: &'a [SessionInfo],
    matched: Option<&'a SessionInfo>,
) -> impl Iterator<Item = &'a SessionInfo> {
    let eligible = move |session: &SessionInfo| {
        let exact = Some(&session.id) == matched.map(|matched| &matched.id);
        exact || (session.parent_id.is_none() && session.time.archived.is_none())
    };
    let mut seen_reply = HashSet::new();
    let cached = store.loaded_sessions().filter(move |session| eligible(session));
    let replies = recent.iter().chain(matched).filter(move |session| {
        eligible(session)
            && !store.session(&session.id).is_some_and(eligible)
            && seen_reply.insert(&session.id)
    });
    cached.chain(replies)
}

"""
a=src.index('            // Carry attention on the ranked row')
b=src.index('            ranked_sessions(sessions,',a)
old=src[a:b]
# Keep stable-order comment from actual HEAD; helper clarifies unique store.
src=src[:a]+'''            // Carry attention on the ranked row: resolving it walks the whole session family.
            let sessions = open_session_rows(store, &state.sessions, matched)
                .map(|session| (session, attention(store, &session.id)));
'''+src[b:]
src=src.replace('            let mut seen = HashSet::new();\n            let matched = state','            let matched = state',1)
src=src.replace('thread_local! {',func+'thread_local! {',1)
d.joinpath('open.sparse').write_text(src)
rank=src[src.index('/// Without a query'):src.index('thread_local! {')]
base='''fn old_rows<'a>(
    store: &'a State,
    recent: &'a [SessionInfo],
    matched: Option<&'a SessionInfo>,
) -> impl Iterator<Item = &'a SessionInfo> {
    let mut seen = HashSet::new();
    store
        .loaded_sessions()
        .chain(recent.iter())
        .chain(matched)
        .filter(move |&session| {
            let exact = Some(&session.id) == matched.map(|matched| &matched.id);
            (exact || (session.parent_id.is_none() && session.time.archived.is_none()))
                && seen.insert(&session.id)
        })
}
'''
# exact original predicate+iterator moving its captures inside helper only.
preamble='''use opencode_api::generated::*;
use opencode_store::{State,Data,Options};
use opencode_api::{client::Client,memory::Memory};
use std::{collections::HashSet,sync::Arc,time::Instant};
use std::hint::black_box;
const RECENT_LIMIT: usize = 8;
'''
tabs=(r/'packages/cli-rs/crates/tui/src/tabs/mod.rs').read_text()
at=tabs.index('pub(crate) fn session_attention('); end=tabs.index('/// Posts `session.view`',at)
attention='''enum Attention { Permission, Question }
'''+tabs[at:end]+'''fn attention(store: &State, id: &SessionID) -> Option<char> {
    session_attention(store, id).map(|attention| match attention {
        Attention::Permission => '!',
        Attention::Question => '?',
    })
}
'''
d.joinpath('linked.parts').write_text(preamble+rank+base+attention)
