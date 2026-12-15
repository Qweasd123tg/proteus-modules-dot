#[cfg(test)]
#[test]
fn fence_completeness_and_provenance_survive_one_plain_code_path() {
    for eol in ["\n", "\r", "\r\n"] {
        for id in ["example", "mermaid"] {
            for registered in [false, true] {
                for suffix in ["", "trailing content"] {
                    let enabled = if registered { vec![id.to_owned()] } else { Vec::new() };
                    let open = format!("Intro paragraph.{eol}{eol}```{id}{eol}α{eol}β");
                    let end_marker = format!("```{eol}{eol}");
                    let full = format!("{open}{eol}{end_marker}{suffix}");
                    let closed_at = open.len() + eol.len() + 3;
                    let mut doc = Document::default();
                    let first = doc.render(&open, &enabled).unwrap();
                    assert!(first["children"].as_array().unwrap().iter().any(|n| n["type"] == "code"));
                    assert_eq!(doc.prefix.bytes, 0);
                    let closed = doc.render(&full, &enabled).unwrap();
                    assert_eq!(doc.prefix.bytes, closed_at, "{full:?}");
                    let node = closed["children"].as_array().unwrap().iter()
                        .find(|n| n["id"] == "code-0").unwrap();
                    let expected = format!("α{eol}β{eol}");
                    if registered {
                        assert_eq!(node["type"], "content");
                        assert_eq!(node["source"], expected);
                    } else {
                        assert_eq!(node["type"], "code");
                        assert_eq!(node["text"], expected);
                    }
                    assert_eq!(doc.render(&full, &enabled).unwrap(), closed);
                    assert_eq!(doc.render(&open, &enabled).unwrap(), first);
                    assert_eq!(doc.prefix.bytes, 0);
                }
            }
        }
    }
    let mut indented = Document::default();
    let plain = indented.render("    α\n    β\n", &[]).unwrap();
    let code = &plain["children"][0];
    assert_eq!(code["type"], "code");
    assert_eq!(code["text"], "α\nβ");
    assert_eq!(indented.prefix.bytes, 0);
}
