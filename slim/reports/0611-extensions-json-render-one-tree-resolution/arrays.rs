
// Append in an isolated test checkout only, after element_tree.rs.
#[cfg(test)]
#[test]
fn arch136_array_owner() {
    use serde_json::json;
    // The new resolver returns the tree together with the input form.
    trait Tree {
        fn tree(self) -> Value;
    }
    impl Tree for Value {
        fn tree(self) -> Value { self }
    }
    impl Tree for (Value, bool) {
        fn tree(self) -> Value {
            assert!(self.1);
            self.0
        }
    }
    for kind in ["Stack", "Card", "Tabs"] {
        let mut matched = [0usize; 4];
        let mut cases = 0;
        let lengths = (1..=80).chain([127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024, 1025, 1999]);
        for n in lengths {
            let mut input = json!({"root":"r","elements":{}});
            let mut ids = Vec::new();
            for i in (1..=n).rev() {
                let id = format!("v{i}");
                input["elements"][&id] = json!({"type":"Text", "props":{"text":id}});
                ids.push(id);
            }
            let mut root = json!({"type":kind,"children":ids});
            if kind == "Tabs" {
                root["props"] = json!({"labels":ids});
            }
            input["elements"]["r"] = root;
            // Parse the same serialized tree the package actually receives.
            let document: Value = serde_json::from_str(&input.to_string()).unwrap();
            let node = &document["elements"]["r"];
            let children = node["children"].as_array().unwrap();
            let source = children.as_ptr();
            let capacity = children.capacity();
            let labels = node["props"]["labels"].as_array().map(|labels| labels.as_ptr());
            let output = resolve(document).unwrap().tree();
            let target = output[if kind == "Tabs" { "tabs" } else { "children" }].as_array().unwrap();
            assert_eq!(target.len(), n);
            matched[0] += usize::from(target.as_ptr() == source);
            matched[1] += usize::from(Some(target.as_ptr()) == labels);
            matched[2] += target.capacity();
            matched[3] += capacity;
            for (id, row) in ids.iter().zip(target) {
                if kind == "Tabs" {
                    assert_eq!(row["label"].as_str(), Some(id.as_str()));
                    assert_eq!(row["children"][0]["text"].as_str(), Some(id.as_str()));
                } else {
                    assert_eq!(row["text"].as_str(), Some(id.as_str()));
                }
            }
            cases += 1;
        }
        println!("owner {kind} {cases} [children,labels,out_cap,in_cap] {matched:?}");
    }
}
