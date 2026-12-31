use opencode_plugin_abi::v2::{Node,Source,ListItem};
pub(crate) fn shell(node: &Node) -> Node {
    match node {
        Node::Box {
            id,
            row,
            gap,
            padding,
            justify,
            align,
            bg,
            layout,
            on_click,
            border,
            padding_sides,
            wrap,
            overflow,
            sticky,
            anchor,
            split,
            interact,
            visible,
            ..
        } => Node::Box {
            id: id.clone(),
            row: *row,
            gap: *gap,
            padding: *padding,
            justify: *justify,
            align: *align,
            bg: bg.clone(),
            layout: *layout,
            on_click: on_click.clone(),
            children: Vec::new(),
            border: border.clone(),
            padding_sides: *padding_sides,
            wrap: *wrap,
            overflow: *overflow,
            sticky: *sticky,
            anchor: anchor.clone(),
            split: *split,
            interact: interact.clone(),
            visible: *visible,
        },
        Node::Scroll { id, height, follow, layout, notify_top, user_scroll, scrollbar, .. } => Node::Scroll {
            id: id.clone(),
            height: *height,
            follow: *follow,
            layout: *layout,
            children: Vec::new(),
            notify_top: notify_top.clone(),
            user_scroll: *user_scroll,
            scrollbar: *scrollbar,
        },
        Node::List { id, row, layout, notify_top, user_scroll, .. } => Node::List {
            id: id.clone(),
            row: *row,
            items: Vec::new(),
            layout: *layout,
            notify_top: notify_top.clone(),
            user_scroll: *user_scroll,
        },
        _ => node.clone(),
    }
}
mod old {use super::*;
pub fn write_out(node: &Node, last: &Node) -> Node {
    fn find<'a>(node: &'a Node, id: &str) -> Option<&'a Node> {
        if node.id() == Some(id) && !matches!(node, Node::Keep { .. }) {
            return Some(node);
        }
        let inside = match node {
            Node::List { items, .. } => items.iter().find_map(|item| find(&item.node, id)),
            _ => None,
        };
        inside.or_else(|| node.children().iter().find_map(|child| find(child, id)))
    }
    fn walk(node: &Node, last: &Node) -> Node {
        match node {
            Node::Keep { key } => find(last, key).cloned().unwrap_or_else(|| node.clone()),
            Node::Box { children, .. } | Node::Scroll { children, .. } => {
                let mut out = node.clone();
                if let Node::Box { children: written, .. } | Node::Scroll { children: written, .. } = &mut out {
                    *written = children.iter().map(|child| walk(child, last)).collect();
                }
                out
            }
            Node::List { items, .. } => {
                let mut out = node.clone();
                if let Node::List { items: written, .. } = &mut out {
                    *written = items
                        .iter()
                        .map(|item| ListItem { node: walk(&item.node, last), estimate: item.estimate })
                        .collect();
                }
                out
            }
            _ => node.clone(),
        }
    }
    walk(node, last)
}
}
mod new {use super::*;
pub fn write_out(node: &Node, last: &Node) -> Node {
    fn find<'a>(node: &'a Node, id: &str) -> Option<&'a Node> {
        if node.id() == Some(id) && !matches!(node, Node::Keep { .. }) {
            return Some(node);
        }
        let inside = match node {
            Node::List { items, .. } => items.iter().find_map(|item| find(&item.node, id)),
            _ => None,
        };
        inside.or_else(|| node.children().iter().find_map(|child| find(child, id)))
    }
    fn walk(node: &Node, last: &Node) -> Node {
        match node {
            Node::Keep { key } => find(last, key).cloned().unwrap_or_else(|| node.clone()),
            Node::Box { children, .. } | Node::Scroll { children, .. } => {
                let mut out = shell(node);
                if let Node::Box { children: written, .. } | Node::Scroll { children: written, .. } = &mut out {
                    *written = children.iter().map(|child| walk(child, last)).collect();
                }
                out
            }
            Node::List { items, .. } => {
                let mut out = shell(node);
                if let Node::List { items: written, .. } = &mut out {
                    *written = items
                        .iter()
                        .map(|item| ListItem { node: walk(&item.node, last), estimate: item.estimate })
                        .collect();
                }
                out
            }
            _ => node.clone(),
        }
    }
    walk(node, last)
}
}
#[cfg(test)]
mod write_out_tests {
    use super::*; use new::write_out;

    fn wrap(mut node: Node, depth: usize) -> Node {
        for i in 0..depth {
            let id = format!("container-{i}");
            node = match if depth > 16 { 0 } else { i % 3 } {
                0 => Node::row(vec![node]).with_id(id),
                1 => Node::scroll(vec![node]).watched("scroll-anchor").with_id(id),
                _ => Node::list(vec![ListItem { node, estimate: (i + 1) as u16 }])
                    .watched("list-anchor")
                    .with_id(id),
            };
        }
        node
    }

    #[test]
    fn write_out_preserves_container_metadata_and_keep_resolution() {
        let payload = Node::Markdown {
            id: Some("payload".into()),
            source: Source::Text("large text β\n".repeat(8192)),
        };
        let keep = Node::Keep { key: "payload".into() };
        for depth in [0, 1, 2, 3, 8, 24, 48] {
            let last = Node::column(vec![payload.clone()]).with_id("previous");
            let expanded = wrap(payload.clone(), depth);
            let offered = wrap(keep.clone(), depth);
            assert_eq!(write_out(&offered, &last), expanded);
            assert_eq!(write_out(&expanded, &last), expanded);
            let missing = wrap(Node::Keep { key: "unknown".into() }, depth);
            assert_eq!(write_out(&missing, &last), missing);
        }
        // A keep may find a nested list item; preserve first match even on a
        // malformed duplicate key, and never recursively resolve a retained keep.
        let other = Node::Markdown { id: Some("payload".into()), source: Source::Text("other".into()) };
        let last = Node::list(vec![
            ListItem { node: Node::column(vec![payload.clone()]).with_id("first"), estimate: 2 },
            ListItem { node: other, estimate: 1 },
        ]).with_id("items");
        assert_eq!(write_out(&keep, &last), payload);
        let remembered = Node::column(vec![Node::Keep { key: "later".into() }]).with_id("retained");
        let use_remembered = Node::Keep { key: "retained".into() };
        assert_eq!(write_out(&use_remembered, &remembered), remembered);
    }
}
fn wrap(mut node:Node,depth:usize)->Node{
 for i in 0..depth{
  let id=format!("container-{i}");
  node=match if depth>16 {0} else {i%3}{
   0=>Node::row(vec![node]).with_id(id),
   1=>Node::scroll(vec![node]).watched("scroll-anchor").with_id(id),
   _=>Node::list(vec![ListItem{node,estimate:(i+1)as u16}]).watched("list-anchor").with_id(id),
  };
 }node
}
fn payload(size:usize)->Node{Node::Markdown{id:Some("payload".into()),source:Source::Text("x".repeat(size))}}
#[test]fn exact_old_new_parity(){
 for depth in [0,1,2,3,8,24,48]{
  for size in [0,1,256,65536,262144]{
   let data=payload(size);
   let last=wrap(data.clone(),depth.min(4));
   let keep=Node::Keep{key:"payload".into()};
   let unknown=Node::Keep{key:"missing".into()};
   for node in [wrap(data.clone(),depth),wrap(keep.clone(),depth),wrap(unknown,depth),
      Node::column(vec![wrap(data.clone(),depth),keep.clone()]).with_id("mixed")]{
    assert_eq!(old::write_out(&node,&last),new::write_out(&node,&last));
   }
  }
 }
}
fn memory()->(u64,u64){
 let s=std::fs::read_to_string("/proc/self/status").unwrap();
 let value=|key:&str|s.lines().find_map(|line|line.strip_prefix(key)).unwrap().split_whitespace().next().unwrap().parse().unwrap();
 (value("VmHWM:"),value("VmRSS:"))
}
fn main(){
 let a:Vec<_>=std::env::args().collect();let mode=&a[1];let depth:usize=a[2].parse().unwrap();let size:usize=a[3].parse().unwrap();let scenario=&a[4];let loops:usize=a[5].parse().unwrap();
 let data=payload(size);let last=wrap(data.clone(),depth.min(4));let node=wrap(if scenario=="keep"{Node::Keep{key:"payload".into()}}else{data},depth);
 let f=if mode=="old"{old::write_out}else{new::write_out};let base=memory();
 let t=std::time::Instant::now();for _ in 0..loops{let result=f(std::hint::black_box(&node),std::hint::black_box(&last));std::hint::black_box(result);}
 let ns=t.elapsed().as_nanos();let after=memory();
 println!("{ns} {} {} {} {}",base.0,base.1,after.0,after.1);
}
