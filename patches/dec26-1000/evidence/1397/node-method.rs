pub(crate) enum ChildKey<'a> {
    Index(usize),
    Setting(&'a str),
    Item(&'a str, usize),
    Tab(usize, usize),
}

macro_rules! find_widget_child {
    ($node:expr, $selected:expr, $visit:ident, $iter:ident, $tab:ty) => {{
        match $node {
            Node::Stack { children, .. }
            | Node::Card { children, .. }
            | Node::Fill { children }
            | Node::Bar { children, .. }
            | Node::Split { children, .. }
            | Node::Disclosure { children, .. }
            | Node::PanelEditor { children } => children
                .$iter()
                .enumerate()
                .find_map(|(i, child)| $visit(child, ChildKey::Index(i))),
            Node::SettingRow { id, control, .. } => $visit(control, ChildKey::Setting(id)),
            Node::Tabs { tabs, .. } => {
                let mut tabs = tabs.$iter().enumerate();
                let descend = |(index, tab): (usize, $tab)| {
                    tab.children
                        .$iter()
                        .enumerate()
                        .find_map(|(i, child)| $visit(child, ChildKey::Tab(index, i)))
                };
                match $selected {
                    Some(index) => tabs.nth(index).and_then(descend),
                    None => tabs.find_map(descend),
                }
            }
            _ => None,
        }
    }};
}


impl Node{
    pub(crate) fn find_child<'a, T>(
        &'a self,
        selected_tab: Option<usize>,
        mut visit: impl FnMut(&'a Node, ChildKey<'a>) -> Option<T>,
    ) -> Option<T> {
        if let Node::Sortable { items, .. } = self {
            return items.iter().find_map(|item| {
                item.children
                    .iter()
                    .enumerate()
                    .find_map(|(i, child)| visit(child, ChildKey::Item(&item.id, i)))
            });
        }
        find_widget_child!(self, selected_tab, visit, iter, &'a Tab)
    }

}
