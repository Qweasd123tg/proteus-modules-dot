from pathlib import Path
import subprocess,difflib
r=Path('<RESTORED_ROOT>/tui-current-ce0f')
d=Path('<PHASE_ROOT>/tui-open-attention-once')
paths=['packages/cli-rs/crates/store/src/asks.rs','packages/cli-rs/crates/tui/src/dialogs/open.rs']
src=[(r/p).read_text() for p in paths]
def replace(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b,1)
a,o=src
a=replace(a,'''impl State {
    /// Begins a read of the permission requests or forms of `ticket`'s location.''','''impl State {
    /// Whether either published request list contains anything. Reads in flight
    /// do not themselves ask for user attention.
    pub fn has_waiting_requests(&self) -> bool {
        !self.permissions.list.is_empty() || !self.forms.list.is_empty()
    }

    /// Begins a read of the permission requests or forms of `ticket`'s location.''')
# Reuse precisely the previously optimized Store source helper, but never the per-row tabs patch.
assert a==Path('<PHASE_ROOT>/tui-open-attention-next/store/asks.rs').read_text()
o=replace(o,'''thread_local! {
    /// Show the last recent-session result immediately on reopen.''','''/// Dispatch the attention projection once under the same immutable Store read.
/// If neither published request list has an item, every family has no attention.
/// Any nonempty list (including global or unrelated requests) keeps the old mapper.
fn ranked_open_sessions<'a>(
    store: &opencode_store::State,
    sessions: impl Iterator<Item = &'a SessionInfo>,
    recent_only: bool,
    tabs: &HashSet<String>,
    current: Option<&str>,
) -> Vec<(&'a SessionInfo, Option<char>)> {
    if store.has_waiting_requests() {
        ranked_sessions(sessions.map(|session| (session, attention(store, &session.id))), recent_only, tabs, current)
    } else {
        ranked_sessions(sessions.map(|session| (session, None)), recent_only, tabs, current)
    }
}

thread_local! {
    /// Show the last recent-session result immediately on reopen.''')
o=replace(o,'''                        && seen.insert(&session.id)
                })
                .map(|session| (session, attention(store, &session.id)));
            ranked_sessions(sessions, state.filter.trim().is_empty(), &tabs, current.as_deref())''','''                        && seen.insert(&session.id)
                });
            ranked_open_sessions(store, sessions, state.filter.trim().is_empty(), &tabs, current.as_deref())''')
o=replace(o,'''    #[test]
    fn ranking_needs_no_initial_sort_of_loaded_sessions() {''','''    #[test]
    fn one_attention_dispatch_matches_the_old_rank_across_published_requests() {
        use opencode_api::{client::Client, generated::{SessionID, V2Event}, memory::Memory};
        use opencode_store::{Data, Options};
        use std::sync::Arc;

        let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
        let data = Data::new(
            Client::with_transport("http://localhost:4096", Arc::new(Memory::new(Vec::new()))).unwrap(),
            Options { directory: "/work".into(), ..Default::default() },
            runtime.handle().clone(),
            || Ok(()),
        );
        let root = SessionID::from("ses_root");
        let child = SessionID::from("ses_child");
        let other = SessionID::from("ses_other");
        let global = SessionID::from("global");
        for (id, parent_id) in [
            (root.clone(), None), (child.clone(), Some(root.clone())),
            (other.clone(), None), (global.clone(), None),
        ] {
            data.remember(SessionInfo {
                id,
                parent_id,
                location: opencode_api::generated::LocationPublicRef { directory: "/work".into() },
                ..Default::default()
            });
        }
        let tabs = [root.0.clone()].into_iter().collect();
        let event = |seq, kind, body| {
            data.apply([serde_json::from_value::<V2Event>(json!({
                "id": format!("evt_{seq}"), "created": seq, "type": kind,
                "location": { "directory": "/work" }, "data": body
            })).unwrap()]);
        };
        let check = |waiting, want, want_global| {
            data.read(|store| {
                assert_eq!(store.has_waiting_requests(), waiting);
                assert_eq!(attention(store, &root), want);
                assert_eq!(attention(store, &child), want);
                assert_eq!(attention(store, &other), None);
                assert_eq!(attention(store, &global), want_global);
                for recent_only in [true, false] {
                    for current in [None, Some(root.as_str())] {
                        let old = ranked_sessions(
                            store.loaded_sessions().map(|session| (session, attention(store, &session.id))),
                            recent_only, &tabs, current,
                        );
                        let new = ranked_open_sessions(store, store.loaded_sessions(), recent_only, &tabs, current);
                        assert_eq!(old.len(), new.len());
                        assert!(old.iter().zip(new).all(|((old, mark), (new, new_mark))|
                            std::ptr::eq(*old, new) && *mark == new_mark));
                    }
                }
            });
        };
        check(false, None, None);
        event(1, "form.created", json!({"form":{"id":"frm_child","sessionID":child,"title":"Choose","fields":[]}}));
        check(true, Some('?'), None);
        event(2, "permission.asked", json!({"id":"per_child","sessionID":child,"action":"read","resources":["a"],"save":[]}));
        check(true, Some('!'), None);
        event(3, "permission.replied", json!({"sessionID":child,"requestID":"per_child","reply":"once"}));
        check(true, Some('?'), None);
        event(4, "form.cancelled", json!({"id":"frm_child","sessionID":child}));
        check(false, None, None);
        event(5, "form.created", json!({"form":{"id":"frm_global","sessionID":global,"title":"Choose","fields":[]}}));
        check(true, None, None);
        // A published global permission must not be hidden by the sessions() API,
        // which excludes this sentinel; the raw request lists govern the dispatch.
        event(6, "permission.asked", json!({"id":"per_global","sessionID":global,"action":"read","resources":["a"],"save":[]}));
        check(true, None, Some('!'));
        event(7, "permission.replied", json!({"sessionID":global,"requestID":"per_global","reply":"once"}));
        check(true, None, None);
        event(8, "form.cancelled", json!({"id":"frm_global","sessionID":global}));
        check(false, None, None);
    }

    #[test]
    fn ranking_needs_no_initial_sort_of_loaded_sessions() {''')
out=[a,o]
patch=''
for path,old,new in zip(paths,src,out):
    for sub,data in [('before',old),('after',new)]:
        f=d/sub/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(data)
    pre=subprocess.check_output(['git','hash-object',str(d/'before'/path)],text=True).strip()
    post=subprocess.check_output(['git','hash-object',str(d/'after'/path)],text=True).strip()
    patch+=f'diff --git a/{path} b/{path}\nindex {pre}..{post} 100644\n'
    patch+=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),f'a/{path}',f'b/{path}'))
    print(path,pre,post)
(d/'candidate.patch').write_text(patch)
