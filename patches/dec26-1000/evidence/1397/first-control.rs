enum FocusTarget<'a> {
    Input(&'a str),
    Picker { id: &'a str, search: bool },
    Tree(&'a str),
    Lanes(&'a str),
    List(&'a str),
    Diff(&'a str),
    Code(&'a str),
    Terminal(&'a str),
}

impl DeclarativeView {
    fn first_control(
        &self,
        node: &Node,
        path: &mut String,
        priority: u8,
        cx: &App,
    ) -> Option<FocusHandle> {
        let target = match node {
            Node::Picker {
                id, search: true, ..
            } if priority == 3 => Some(FocusTarget::Picker { id, search: true }),
            Node::Picker { id, .. } if priority == 0 => {
                Some(FocusTarget::Picker { id, search: false })
            }
            Node::Tree { id, .. } if priority == 1 => Some(FocusTarget::Tree(id)),
            Node::Lanes { id, .. } if priority == 1 => Some(FocusTarget::Lanes(id)),
            Node::List { id, .. } if priority == 1 => Some(FocusTarget::List(id)),
            Node::Diff { id, .. } if priority == 1 => Some(FocusTarget::Diff(id)),
            Node::Terminal { id, .. } if priority == 1 => Some(FocusTarget::Terminal(id)),
            Node::Code { id, .. } if priority == 1 => Some(FocusTarget::Code(id)),
            Node::Input { id, search, .. }
                if matches!((*search, priority), (true, 3) | (false, 2)) =>
            {
                Some(FocusTarget::Input(id))
            }
            _ => None,
        };
        if let Some(focus) = target.and_then(|target| self.target_focus(target, cx)) {
            return Some(focus);
        }
        if let Node::Disclosure { id, open, .. } = node
            && !self.fields.disclosures.get(id).copied().unwrap_or(*open)
        {
            return None;
        }
        const ROOT: &str = "root";
        let selected = match node {
            Node::Tabs { tabs, .. } => {
                Some(self.selected_tab(if path.is_empty() { ROOT } else { path }, tabs.len()))
            }
            _ => None,
        };
        node.find_child(selected, |child, key| {
            use std::fmt::Write as _;
            let parent = path.len();
            // No path is needed before the first explicit tab selection.
            if !self.tabs.is_empty() {
                if path.is_empty() {
                    path.push_str(ROOT);
                }
                match key {
                    ChildKey::Index(i) => write!(path, ".{i}"),
                    ChildKey::Setting(id) => write!(path, ".setting({}:{id})", id.len()),
                    ChildKey::Item(id, i) => write!(path, ".sort({}:{id}).{i}", id.len()),
                    ChildKey::Tab(tab, i) => write!(path, ".{tab}.{i}"),
                }
                .expect("writing to a String");
            }
            let focus = self.first_control(child, path, priority, cx);
            path.truncate(parent);
            focus
        })
    }

}
