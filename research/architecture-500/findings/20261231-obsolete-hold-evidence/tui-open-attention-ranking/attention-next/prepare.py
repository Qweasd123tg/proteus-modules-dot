from pathlib import Path
import shutil
r=Path('<RESTORED_ROOT>/tui-current-ce0f/packages/cli-rs/crates')
d=Path('<PHASE_ROOT>/tui-open-attention-next')
shutil.copytree(r/'store/src', d/'store',dirs_exist_ok=True)
asks=(r/'store/src/asks.rs').read_text()
assert (d/'store/asks.rs').read_text()==asks
w="""    /// Whether either published request list contains anything. Reads in flight
    /// do not themselves ask for user attention.
    pub fn has_waiting_requests(&self) -> bool {
        !self.permissions.list.is_empty() || !self.forms.list.is_empty()
    }

"""
s=asks.replace('impl State {\n    /// Begins a read', 'impl State {\n'+w+'    /// Begins a read',1)
assert s!=asks
(d/'asks.before').write_text(asks);(d/'store/asks.rs').write_text(s)
t=(r/'tui/src/tabs/mod.rs').read_text();old='''pub(crate) fn session_attention(state: &State, session: &SessionID) -> Option<Attention> {
    let root = state.root(session);'''
new='''pub(crate) fn session_attention(state: &State, session: &SessionID) -> Option<Attention> {
    if !state.has_waiting_requests() {
        return None;
    }
    let root = state.root(session);'''
assert old in t
(d/'tabs.before').write_text(t);(d/'tabs.new').write_text(t.replace(old,new,1))
