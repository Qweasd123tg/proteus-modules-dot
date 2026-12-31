
use std::sync::Arc;
#[derive(Clone,Debug,PartialEq)] struct Tab {children:Vec<Node>}
#[derive(Clone,Debug,PartialEq)] struct Item {id:String,children:Arc<[Node]>}
#[derive(Clone,Debug,PartialEq)] enum Node {
 Stack{children:Vec<Node>},Card{children:Vec<Node>},Fill{children:Vec<Node>},Bar{children:Vec<Node>},Split{children:Vec<Node>},Disclosure{children:Vec<Node>},PanelEditor{children:Vec<Node>},SettingRow{id:String, control:Box<Node>},Sortable{items:Vec<Item>},Tabs{tabs:Vec<Tab>},Leaf(usize)
}
enum ChildKey<'a>{Index(usize),Setting(&'a str),Item(&'a str,usize),Tab(usize,usize)}
// Both walks use this child order for ordinary vector-backed branches.
// Sortable items need separate handling because their children are shared.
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

/// A fresh frame can replace immutable payload handles. A shared snapshot
/// or sortable drag subtree is still visited, without cloning or mutating it.
pub(crate) enum NodeAccess<'a> {
    Shared(&'a Node),
    Unique(&'a mut Node),
}

impl<'a> NodeAccess<'a> {
    pub(crate) fn visit(self, each: &mut impl for<'node> FnMut(NodeAccess<'node>)) {
        match self {
            Self::Shared(root) => root.visit(&mut |node| each(NodeAccess::Shared(node))),
            Self::Unique(root) => {
                each(NodeAccess::Unique(&mut *root));
                if let Node::Sortable { items, .. } = root {
                    for item in items {
                        if let Some(children) = Arc::get_mut(&mut item.children) {
                            for child in children {
                                NodeAccess::Unique(child).visit(each);
                            }
                        } else {
                            for child in item.children.iter() {
                                NodeAccess::Shared(child).visit(each);
                            }
                        }
                    }
                    return;
                }
                let mut visit = |child: &'a mut Node, _: ChildKey<'a>| {
                    NodeAccess::Unique(child).visit(each);
                    None::<()>
                };
                find_widget_child!(root, None::<usize>, visit, iter_mut, &'a mut Tab);
            }
        }
    }
}

impl Node {
    /// Enumerate direct children in declaration order. Validation and field
    /// preparation include hidden controls; navigation selects one tab.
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

    pub(crate) fn visit_children(&self, mut each: impl FnMut(&Node)) {
        self.find_child(None, |child, _| {
            each(child);
            None::<()>
        });
    }

    pub fn visit<'a>(&'a self, each: &mut impl FnMut(&'a Node)) {
        self.any(&mut |node| {
            each(node);
            false
        });
    }

    /// Test the root first, then children in stored order, stopping on the first match.
    pub(crate) fn any<'a>(&'a self, matches: &mut impl FnMut(&'a Node) -> bool) -> bool {
        self.find_map(0, &mut |node, _| matches(node).then_some(()))
            .is_some()
    }

    /// Recover the first matching node without a second traversal.
    pub(crate) fn first_matching<'a>(
        &'a self,
        matches: &mut impl FnMut(&'a Node) -> bool,
    ) -> Option<&'a Node> {
        self.find_map(0, &mut |node, _| matches(node).then_some(node))
    }

    /// Visitors and validation share the same pre-order walk.
    /// Stop at the first match or validation error, including inside a tab or item.
    fn find_map<'a, T>(
        &'a self,
        depth: usize,
        visit: &mut impl FnMut(&'a Node, usize) -> Option<T>,
    ) -> Option<T> {
        if let Some(found) = visit(self, depth) {
            return Some(found);
        }
        self.find_child(None, |child, _| child.find_map(depth + 1, visit))
    }

}

fn main(){
 let shared:Arc<[Node]>=vec![Node::Leaf(10)].into();
 let mut node=Node::Stack{children:vec![Node::Card{children:vec![Node::Leaf(1)]},Node::Fill{children:vec![Node::Leaf(2)]},Node::Bar{children:vec![Node::Leaf(3)]},Node::Split{children:vec![Node::Leaf(4)]},Node::Disclosure{children:vec![Node::Leaf(5)]},Node::PanelEditor{children:vec![Node::Leaf(6)]},Node::SettingRow{id:"a".into(),control:Box::new(Node::Leaf(7))},Node::Sortable{items:vec![Item{id:"unique".into(),children:vec![Node::Leaf(8),Node::Leaf(9)].into()},Item{id:"shared".into(),children:shared.clone()}]},Node::Tabs{tabs:vec![Tab{children:vec![Node::Leaf(11)]},Tab{children:vec![Node::Leaf(12)]}]}]};
 let mut before=vec![];node.visit(&mut |n|if let Node::Leaf(n)=n{before.push(*n)});
 let mut got=vec![];NodeAccess::Unique(&mut node).visit(&mut |n|match n{NodeAccess::Unique(Node::Leaf(n))=>{got.push((*n,true));*n+=100},NodeAccess::Shared(Node::Leaf(n))=>got.push((*n,false)),_=>{}});
 assert_eq!(before,(1..=12).collect::<Vec<_>>());assert_eq!(got,before.iter().map(|n|(*n,*n!=10)).collect::<Vec<_>>());
 let mut after=vec![];node.visit(&mut |n|if let Node::Leaf(n)=n{after.push(*n)});
 assert_eq!(after,before.iter().map(|n|if *n==10{*n}else{*n+100}).collect::<Vec<_>>());
 assert_eq!(&*shared,&[Node::Leaf(10)]);
 println!("all composites exact order, shared Arc child visited without mutation");
}
