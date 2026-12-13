// Logic only. No synthetic GPUI view or mocked settings reader.
#![allow(dead_code, unused_imports)]
mod settings;
mod tags {
    use crate::settings::catalog::editable_field;
    use crate::settings::*;
    use proteus_contracts::domain::{ConfigChoice as Choice, ConfigValueSchema as Schema};
    use serde_json::{Value, json};
    mod suggest;
    #[derive(Debug, PartialEq)]
    enum Fit { Below, Fill, Fixed }
    include!("extracted.rs");

    fn array_of(kind: Schema) -> Schema {
        Schema::Array { items: Box::new(kind) }
    }

    #[test]
    fn field_matrix() {
        let mixed = Schema::Enum {
            options: vec![
                Choice { title: "a".into(), value: json!(7) },
                Choice { title: "Bee".into(), value: json!("b") },
            ],
        };
        let plain = Schema::choices(&[("a", "b"), ("b", "Bee"), ("a", "later"), ("", "Blank")]);
        let atoms = [
            Schema::Boolean {}, Schema::Number {},
            Schema::String { secret: false, multiline: false },
            Schema::String { secret: false, multiline: true },
            Schema::String { secret: true, multiline: false },
            Schema::String { secret: true, multiline: true },
            Schema::Enum { options: vec![] }, plain, mixed,
            Schema::Integer { minimum: None, maximum: Some(20) },
            Schema::Object { fields: vec![] }, Schema::Json {},
        ];
        let defaults = [None, Some(json!(1)), Some(json!("a")), Some(json!(null)),
                        Some(json!(["a", "c", 1, "", "a", "日本語"]))];
        let mut rows = 0;
        for (atom, mut schema) in atoms.into_iter().enumerate() {
            for depth in 0..3 {
                for default in &defaults {
                    let mut f = ConfigField::new("list", "L", "", schema.clone());
                    f.default = default.clone();
                    let (tag, fit) = shape(&f);
                    let mut leaves = vec![];
                    text_leaves(FieldPath::new("slot", "m", "list"), &f, &mut |p, fmt, _, input| {
                        leaves.push((p.keys, fmt, input));
                    });
                    let expected = depth == 1 && matches!(atom, 2 | 6 | 7);
                    assert_eq!(tag, expected);
                    assert_eq!(leaves.iter().any(|l| l.2), expected && atom != 6);
                    if tag {
                        assert_eq!(fit, Fit::Below);
                        assert!(leaves.iter().all(|l| l.1 == TextFormat::Lines));
                    }
                    let labels = ["", "a", "b", "other", "日本語"].map(|s| tag_label(&f, &json!(s)));
                    let added = ["", "a", "b", "Bee", "later", " custom * "].map(|s| added_value(&f, s));
                    assert_eq!(tag_label(&f, &json!(7)), "JSON: 7");
                    assert_eq!(added[0], None);
                    assert_eq!(added[1], if depth == 1 && atom == 8 { Some(json!(7)) } else { Some(json!("a")) });
                    assert_eq!(added[2], Some(json!("b")));
                    assert_eq!(labels[1], if depth == 1 && atom == 7 { "b" } else { "a" });
                    let suggestions = ["", "b", "later", "日"].map(|q| [
                        suggest::visible(&f, None, &[], q),
                        suggest::visible(&f, None, &[json!("a"), json!(7)], q),
                    ]);
                    println!("\nTRACE {rows} {tag} {fit:?} {leaves:?} {labels:?} {added:?} {suggestions:?}");
                    rows += 1;
                }
                schema = array_of(schema);
            }
        }
        assert_eq!(rows, 180);
    }

    #[test]
    fn grouped_inputs_keep_paths_and_order() {
        let field = |key: &str, value| ConfigField::new(key, key, "", value);
        let group = field("group", Schema::Object { fields: vec![
            field("skip", array_of(Schema::Enum { options: vec![] })),
            field("one", Schema::strings()),
            field("sub", Schema::Object { fields: vec![
                field("many", array_of(Schema::String { multiline: true, secret: false })),
                field("two", array_of(Schema::choices(&[("a", "b")]))),
            ]}),
        ]});
        let mut fields = vec![];
        text_leaves(FieldPath::new("slot", "m", "group"), &group, &mut |p, fmt, _, input| {
            fields.push((p.keys.join("."), fmt, input));
        });
        assert_eq!(fields, vec![
            ("group.one".into(), TextFormat::Lines, true),
            ("group.sub.many".into(), TextFormat::StringArrayJson, false),
            ("group.sub.two".into(), TextFormat::Lines, true),
        ]);
    }
}
