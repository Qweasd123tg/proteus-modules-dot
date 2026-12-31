from pathlib import Path
d=Path('/tmp/tui-usage-layout')
s=(d/'changes.rs').read_text()
s=s.replace('''    pub const INFO: Self = Self(1);''','''    /// Either usage or another session-info change. Existing consumers of
    /// INFO continue to see both, including root family totals and retries.
    pub const INFO: Self = Self(Self::USAGE.0 | Self::OTHER_INFO.0);
    /// A session-info change not certified to update only cost and tokens.
    pub const OTHER_INFO: Self = Self(1 << 9);
    pub(crate) const USAGE: Self = Self(1);''',1)
# Test native Store/Dirty exact using existing private tests? place before existing tests.
(d/'changes.rs.new').write_text(s)
s=(d/'sessions.rs').read_text()
a=s.index('    fn edit_info(&mut self, id: &SessionID, f: impl FnOnce(&mut SessionInfo)) {')
b=s.index('\n    /// True when a session read',a)
old=s[a:b]
s=s[:a]+'''    fn edit_info(&mut self, id: &SessionID, f: impl FnOnce(&mut SessionInfo)) {
        self.edit_info_with(id, Touched::INFO, f);
    }

    fn edit_info_with(&mut self, id: &SessionID, touched: Touched, f: impl FnOnce(&mut SessionInfo)) {
        let Some(key) = self.sessions.key(id) else { return };
        let Some(info) = &mut self.sessions[key].info else { return };
        f(info);
        self.touch_key(key, touched);
        // A child's cost is part of its root's.
        let root = self.root_key(key);
        self.touch_key(root, touched);
    }
'''+s[b:]
s=s.replace('''        self.edit_info(&data.session_id, |info| {
            info.cost = data.cost;
            info.tokens = data.tokens.clone();
        });''','''        self.edit_info_with(&data.session_id, Touched::USAGE, |info| {
            info.cost = data.cost;
            info.tokens = data.tokens.clone();
        });''')
(d/'sessions.rs.new').write_text(s)
s=(d/'list.rs').read_text()
# right before old if !force
needle='''        if !force && !changes.has(session, Touched::SHAPE | Touched::CONTENT) {'''
replacement='''        if force
            && !catalogs && !pending && !permissions && !children
            && changes.has(session, Touched::INFO)
            && !changes.has(session, Touched::OTHER_INFO | Touched::SHAPE | Touched::STATUS | Touched::CONTENT)
            && self.0.reuse_usage_projection(tui)
        {
            // Session cost and token totals do not participate in the transcript
            // structure. Reuse only the adjacent projection, but keep the full
            // existing mounted-row refresh, callbacks and trailing checks.
            self.0.render_window(tui, |_| true);
            return;
        }
'''+needle
assert needle in s;s=s.replace(needle,replacement,1)
needle='''    /// A store sync or a local change (settings, group disclosure, tool claims) can change row structure'''
a=s.index(needle)
s=s[:a]+'''    fn reuse_usage_projection(&self, tui: &Tui) -> bool {
        if !tui.synced() || !self.find_pinned.borrow().is_empty() || self.find.borrow().snapshot().is_some() {
            return false;
        }
        let Some(revision) = tui.data.flushed_revision() else { return false };
        let mut model = self.model.borrow_mut();
        if model.projected_at.and_then(|prior| prior.checked_add(1)) != Some(revision) {
            return false;
        }
        model.projected_at = Some(revision);
        true
    }

'''+s[a:]
(d/'list.rs.new').write_text(s)
