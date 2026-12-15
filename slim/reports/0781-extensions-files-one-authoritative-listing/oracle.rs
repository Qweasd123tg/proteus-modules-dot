#[cfg(test)]
#[test]
fn only_fresh_complete_parent_can_disprove_an_entry() {
    for width in [1, 15, 16, 23, 41] {
        for state in 0..6 {
            for target in [None, Some("directory"), Some("file")] {
                let mut project = Project::default();
                let mut entries = Vec::new();
                for i in 0..width {
                    let name = format!("neighbor-{i}");
                    entries.push(proteus_extension::json!({
                        "name":name,"path":name,"kind":"directory"
                    }));
                    project.reveal(&format!("{name}/leaf.txt"));
                }
                if let Some(kind) = target {
                    entries.push(proteus_extension::json!({
                        "name":"entry","path":"entry","kind":kind
                    }));
                }
                // Order and duplicate folder names do not change the proof.
                entries.reverse();
                entries.push(entries.last().unwrap().clone());
                let listing = Rc::new(Listing::parse(&proteus_extension::json!({
                    "truncated":state==4,"entries":entries
                })));
                match state {
                    0 => {}
                    1 => { project.listings.insert(String::new(), Failed); }
                    2 => { project.listings.insert(String::new(), Parked); }
                    3 => { project.listings.insert(String::new(), Stale(listing)); }
                    _ => { project.listings.insert(String::new(), Fresh(listing)); }
                }
                project.reveal("entry/leaf.txt");
                assert!(project.is_expanded("entry"));
                assert_eq!(project.exists("entry"), state!=5 || target.is_some(),
                           "exists width={width} state={state} target={target:?}");
                project.prune();
                assert_eq!(project.is_expanded("entry"), state!=5 || target==Some("directory"),
                           "expanded width={width} state={state} target={target:?}");
                assert!(project.exists("") && project.is_expanded(""));
                for i in 0..width {
                    assert!(project.is_expanded(&format!("neighbor-{i}")));
                }
            }
        }
    }
}
