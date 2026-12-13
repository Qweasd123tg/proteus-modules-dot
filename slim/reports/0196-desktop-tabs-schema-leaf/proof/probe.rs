//! Synthetic persisted tab layouts, using the public crate as an external consumer.
use proteus_tabs::{Axis, Edge, Node, Pane, PaneId, Size, TabLayout};

fn check(name: &str, input: &str, expected: &str) {
    let (class, output) = match serde_json::from_str::<TabLayout>(input) {
        Err(e) => ("serde", e.to_string()),
        Ok(layout) => match layout.validate() {
            Err(e) => ("validate", e),
            Ok(()) => {
                let bytes = serde_json::to_vec(&layout).unwrap();
                let restored: TabLayout = serde_json::from_slice(&bytes).unwrap();
                assert_eq!(layout, restored);
                assert_eq!(serde_json::to_vec(&restored).unwrap(), bytes);
                assert_eq!(layout.rects_in(777., 399.), restored.rects_in(777., 399.));
                ("ok", String::from_utf8(bytes).unwrap())
            }
        },
    };
    assert_eq!(class, expected, "{name}: {output}");
    println!("{name}\t{class}\t{output}");
}

fn live(name: &str, state: &TabLayout) {
    state.validate().unwrap();
    let raw = serde_json::to_string(state).unwrap();
    assert!(!raw.contains("\"history\"") && !raw.contains("\"closed\""));
    check(name, &raw, "ok");
}

#[test]
fn persisted_layouts() {
    let blank = TabLayout::default();
    assert_eq!(blank.root, Node::Pane(Pane::new(PaneId(0))));
    assert_eq!(Edge::Left.axis(), Axis::Row);
    assert_eq!(Edge::Bottom.axis(), Axis::Column);
    assert!(Size::Weight(1.).is_valid() && Size::Fixed(32.).is_fixed());
    live("empty", &blank);

    let mut layout = blank;
    let chat = "chat:/synthetic/session";
    layout.open(chat, |_| false);
    layout.open("codex:second", |_| false);
    layout.set_pinned(chat, true);
    layout.activate(PaneId(0), chat);
    live("pinned", &layout);
    layout.open_preview("files:résumé/абв.rs", |_| true);
    assert_eq!(layout.pane_count(), 2);
    live("preview", &layout);
    layout.keep("files:résumé/абв.rs");
    layout.lock_pane(layout.focused, true, 900., 500., 4.);
    assert!(layout.is_locked(layout.focused));
    live("locked", &layout);
    layout.close("codex:second");
    assert_eq!(layout.closed_ids().count(), 1);
    live("closed-skipped", &layout);
    let tab = layout.take_closed(|_| true).unwrap();
    layout.restore_closed(&tab);
    live("restored", &layout);

    const SAMPLE: &str = r#"{"root":{"split":{"axis":"row","children":[{"size":{"weight":1.0},"node":{"pane":{"id":1,"tabs":["chat:/c"],"pinned":1,"active":"chat:/c"}}},{"size":{"fixed":300.0},"node":{"pane":{"id":2,"tabs":["files:f"],"pinned":0,"active":"files:f"}}}]}},"focused":2,"last_chat":"chat:/c","preview":"files:f","next_id":3}"#;
    for axis in ["row", "column"] {
        for second in [r#""fixed":300.0"#, r#""weight":2.5"#, r#""fixed":0.25"#] {
            for (i, locked) in ["", r#","locked":false"#, r#","locked":true"#]
                .iter()
                .enumerate()
            {
                for focus in [1, 2] {
                    let wire = SAMPLE
                        .replace("row", axis)
                        .replace(r#""fixed":300.0"#, second)
                        .replace(r#""id":2"#, &format!(r#""id":2{locked}"#))
                        .replace(r#""focused":2"#, &format!(r#""focused":{focus}"#));
                    let canonical =
                        serde_json::to_string(&serde_json::from_str::<TabLayout>(&wire).unwrap())
                            .unwrap();
                    assert_eq!(canonical.contains("\"locked\""), i == 2);
                    check(
                        &format!("{axis}/{second}/lock{i}/focus{focus}"),
                        &wire,
                        "ok",
                    );
                }
            }
        }
    }
    let high = SAMPLE
        .replace(r#""id":1"#, r#""id":4294967294"#)
        .replace(r#""next_id":3"#, r#""next_id":4294967295"#);
    check("high-id", &high, "ok");
    let nested = SAMPLE.replace(r#"{"pane":{"id":2,"tabs":["files:f"],"pinned":0,"active":"files:f"}}"#,r#"{"split":{"axis":"column","children":[{"size":{"weight":1},"node":{"pane":{"id":2,"tabs":["files:f"],"pinned":0,"active":"files:f"}}},{"size":{"weight":1},"node":{"pane":{"id":3,"tabs":["files:g"],"pinned":0,"active":"files:g"}}}]}}"#).replace(r#""next_id":3"#,r#""next_id":4"#);
    check("nested", &nested, "ok");
    check(
        "repeated-axis",
        &nested.replace("column", "row"),
        "validate",
    );
    for (name, old, replace, expected) in [
        (
            "unknown-layout",
            r#""next_id":3"#,
            r#""next_id":3,"other":1"#,
            "serde",
        ),
        (
            "closed-unexpected",
            r#""next_id":3"#,
            r#""next_id":3,"closed":[]"#,
            "serde",
        ),
        (
            "split-field",
            r#""axis":"row""#,
            r#""axis":"row","other":null"#,
            "serde",
        ),
        (
            "child-field",
            r#""fixed":300.0}"#,
            r#""fixed":300.0},"junk":3"#,
            "serde",
        ),
        ("pane-field", r#""id":1"#, r#""id":1,"other":null"#, "serde"),
        (
            "history-unexpected",
            r#""id":1"#,
            r#""id":1,"history":[]"#,
            "serde",
        ),
        (
            "malformed-lock",
            r#""id":1"#,
            r#""id":1,"locked":1"#,
            "serde",
        ),
        ("duplicate-id", r#""id":1"#, r#""id":1,"id":2"#, "serde"),
        ("negative", r#""id":1"#, r#""id":-1"#, "serde"),
        ("overflow", r#""id":1"#, r#""id":4294967296"#, "serde"),
        ("missing-pin", r#""pinned":1,"#, "", "serde"),
        ("bad-axis", "row", "Row", "serde"),
        ("bad-node", r#""split""#, r#""Split""#, "serde"),
        ("bad-size", "fixed", "pixels", "serde"),
        ("bad-size-value", "300.0", "null", "serde"),
        (
            "fixed-only",
            r#""weight":1.0"#,
            r#""fixed":1.0"#,
            "validate",
        ),
        (
            "zero-weight",
            r#""weight":1.0"#,
            r#""weight":0.0"#,
            "validate",
        ),
        ("negative-fixed", "300.0", "-50.0", "validate"),
        ("duplicate-pane", r#""id":1"#, r#""id":2"#, "validate"),
        (
            "missing-focus",
            r#""focused":2"#,
            r#""focused":9"#,
            "validate",
        ),
        ("bad-next", r#""next_id":3"#, r#""next_id":2"#, "validate"),
        ("overpin", r#""pinned":1"#, r#""pinned":2"#, "validate"),
        (
            "pinned-preview",
            r#""pinned":0"#,
            r#""pinned":1"#,
            "validate",
        ),
        (
            "missing-active",
            r#""active":"files:f""#,
            r#""active":null"#,
            "validate",
        ),
        (
            "bad-chat",
            r#""last_chat":"chat:/c""#,
            r#""last_chat":"chat:/not-open""#,
            "validate",
        ),
        (
            "absent-preview",
            r#""preview":"files:f""#,
            r#""preview":"files:other""#,
            "validate",
        ),
        ("doubled-tab", "files:f", "chat:/c", "validate"),
    ] {
        let wire = SAMPLE.replace(old, replace);
        assert_ne!(SAMPLE, wire, "{name}");
        check(name, &wire, expected);
    }
}
