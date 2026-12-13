use super::model_profile::OpenAiModelProfile as Profile;
use super::transport_fixture::{codex_prefix, go_transport};
use crate::adapters::config_schema::config_schema;
use proteus_contracts::domain::ConfigValueSchema as Kind;
use serde_json::{Value, json};

const KEYS: [&str; 7] = [
    "supports_image_input",
    "supports_parallel_tool_calls",
    "supports_freeform_tools",
    "supports_json_schema",
    "supports_reasoning_config",
    "supports_compaction",
    "support_verbosity",
];

fn fields(config: &Value, key: &str, default: Option<bool>) -> String {
    let original = config.clone();
    let schema = config_schema(config);
    schema.validate().unwrap();
    let grp = schema
        .fields
        .iter()
        .find(|f| f.key == "capabilities")
        .unwrap();
    let Kind::Object { fields } = &grp.value else {
        panic!("no capability group")
    };
    let mut found = fields.iter().filter(|f| f.key == key);
    let f = found.next().unwrap();
    assert!(found.next().is_none());
    assert_eq!(f.default, default.map(Value::Bool), "{config}");
    assert_eq!(
        f.description.contains("некорректно"),
        default.is_none(),
        "{config}"
    );
    assert!(schema.fields.iter().all(|f| f.key != key));
    assert_eq!(config, &original);
    serde_json::to_string(&schema).unwrap()
}
fn profile(config: &Value, key: &str, expected: Result<bool, String>) -> String {
    let mut input = config.clone();
    if key == "support_verbosity" {
        input["verbosity"] = json!("low");
    }
    let actual = Profile::take_from_config(&mut input);
    let expect = match expected {
        Ok(false) if key == "support_verbosity" => {
            Err("openai verbosity/default_verbosity requires support_verbosity = true".to_string())
        }
        other => other,
    };
    match (expect, actual) {
        (Ok(v), Ok(p)) => {
            if key == "support_verbosity" {
                assert_eq!(p.verbosity, Some("low"));
            } else {
                assert_eq!(
                    serde_json::to_value(&p.capabilities).unwrap()[key],
                    json!(v),
                    "{key} {config}"
                );
            }
            format!("{p:?}")
        }
        (Err(e), Err(a)) => {
            assert_eq!(a.to_string(), e, "{key} {config}");
            e
        }
        (e, a) => panic!("expected {e:?} found {a:?} for {key} {config}"),
    }
}
fn emit(kind: &str, n: usize, config: &Value, details: &str, wire: &str) {
    println!("ARCH59|{kind}|{n}|{config}|{details}|{wire}");
}
fn oracle(
    key: &str,
    flat: &Option<Value>,
    nested: &Option<Value>,
    fallback: bool,
) -> Result<bool, String> {
    if let Some(v) = nested {
        return v
            .as_bool()
            .ok_or_else(|| format!("openai capabilities.{key} must be a boolean"));
    }
    if let Some(v) = flat {
        return v
            .as_bool()
            .ok_or_else(|| format!("openai {key} must be a boolean"));
    }
    Ok(fallback)
}
fn probe(n: usize, key: &str, config: &Value, expected: Result<bool, String>, kind: &str) {
    let wire = fields(config, key, expected.as_ref().ok().copied());
    let details = profile(config, key, expected);
    emit(kind, n, config, &details, &wire);
}
#[test]
fn exhaustive_projection() {
    let states = [
        None,
        Some(json!(false)),
        Some(json!(true)),
        Some(json!(null)),
        Some(json!("yes")),
        Some(json!(0)),
        Some(json!({})),
    ];
    let endpoints = [
        (None, true),
        (Some(json!("https://api.openai.com/v1/")), true),
        (Some(json!("https://api.openai.com:443/v1///?q=1")), true),
        (Some(json!("https://fixture.invalid/v1")), false),
        (Some(json!("http://api.openai.com/v1")), false),
        (Some(json!("https://api.openai.com/v2")), false),
        (Some(json!("not a url")), false),
        (Some(json!(null)), true),
    ];
    let mut n = 0;
    for key in KEYS {
        for (url, b) in &endpoints {
            for f in &states {
                for nested in &states {
                    let mut c = json!({"implementation":"openai_compatible","capabilities":{}});
                    if let Some(x) = url {
                        c["base_url"] = x.clone();
                    }
                    if let Some(x) = f {
                        c[key] = x.clone();
                    }
                    if let Some(x) = nested {
                        c["capabilities"][key] = x.clone();
                    }
                    let want = oracle(key, f, nested, key == "supports_compaction" && *b);
                    probe(n, key, &c, want, "flags");
                    n += 1;
                }
            }
        }
    }
    assert_eq!(n, 2744);
    // Distinguish a missing key from a present null and last-member behavior in a parsed JSON document.
    let rows = [
        (
            r#"{"supports_image_input":true,"supports_image_input":false}"#,
            Ok(false),
        ),
        (
            r#"{"supports_image_input":false,"supports_image_input":true}"#,
            Ok(true),
        ),
        (
            r#"{"supports_image_input":true,"supports_image_input":null}"#,
            Err("openai supports_image_input must be a boolean"),
        ),
        (
            r#"{"supports_image_input":null,"capabilities":{"supports_image_input":false,"supports_image_input":true}}"#,
            Ok(true),
        ),
        (
            r#"{"supports_image_input":true,"capabilities":{"supports_image_input":false,"supports_image_input":null}}"#,
            Err("openai capabilities.supports_image_input must be a boolean"),
        ),
        (
            r#"{"supports_image_input":true,"capabilities":{"supports_image_input":false},"capabilities":{}}"#,
            Ok(true),
        ),
        (
            r#"{"supports_image_input":false,"capabilities":null}"#,
            Ok(false),
        ),
        (r#"{"capabilities":null}"#, Ok(false)),
        (r#"{}"#, Ok(false)),
    ];
    for (i, (s, v)) in rows.iter().enumerate() {
        let mut c: Value = serde_json::from_str(s).unwrap();
        c["implementation"] = json!("openai_compatible");
        probe(
            i,
            "supports_image_input",
            &c,
            v.map_err(str::to_string),
            "raw",
        );
    }
    // Non-object non-null capabilities are rejected on load, but form fallback is retained.
    for (i, v) in [json!([]), json!(0), json!("not object"), json!(false)]
        .into_iter()
        .enumerate()
    {
        let c = json!({"implementation":"openai_compatible","supports_image_input":true,"capabilities":v});
        let wire = fields(&c, "supports_image_input", Some(true));
        let err = Profile::from_provider_config(&c).unwrap_err().to_string();
        assert_eq!(err, "openai capabilities must be an object");
        emit("shape", i, &c, &err, &wire);
    }
    // Confirm the order of rejects stays specific even when a second setting is also bad.
    for (i,(mut c,err)) in [
        (json!({"support_verbosity":null,"store":true}),"openai support_verbosity must be a boolean"),
        (json!({"support_verbosity":false,"verbosity":"low","supports_image_input":null}),"openai verbosity/default_verbosity requires support_verbosity = true"),
        (json!({"supports_image_input":null,"capabilities":{"hosted_tools":["file_search","file_search"]}}),"openai capabilities.hosted_tools contains duplicate 'file_search'"),
        (json!({"supports_image_input":null,"supports_compaction":null}),"openai supports_image_input must be a boolean"),
        (json!({"capabilities":{"supports_compaction":null,"supports_reasoning_config":null}}),"openai capabilities.supports_reasoning_config must be a boolean"),
        (json!({"store":true,"supports_compaction":null}),"openai store/item_ids_enabled require provider item ids in canonical history, which Proteus does not support yet"),
    ].into_iter().enumerate() {
        c["implementation"]=json!("openai_compatible");
        assert_eq!(Profile::from_provider_config(&c).unwrap_err().to_string(),err);
        let schema=config_schema(&c);schema.validate().unwrap();
        emit("order",i,&c,err,&serde_json::to_string(&schema).unwrap());
    }
    // Transport prefix only: no client, no auth object and no request.
    let mut ci = 0;
    for flat in &states {
        for nested in &states {
            let mut c = json!({"implementation":"openai_codex","capabilities":{}});
            if let Some(x) = flat {
                c["supports_compaction"] = x.clone();
            }
            if let Some(x) = nested {
                c["capabilities"]["supports_compaction"] = x.clone();
            }
            let schema = config_schema(&c);
            schema.validate().unwrap();
            assert_eq!(schema.fields.len(), 1);
            let p = codex_prefix(c.clone()).unwrap();
            assert_eq!(
                p["supports_compaction"],
                flat.clone().unwrap_or(json!(true))
            );
            assert_eq!(
                p["base_url"],
                json!("https://chatgpt.com/backend-api/codex")
            );
            let result = profile(
                &p,
                "supports_compaction",
                oracle("supports_compaction", flat, nested, true),
            );
            emit(
                "codex",
                ci,
                &c,
                &result,
                &serde_json::to_string(&schema).unwrap(),
            );
            ci += 1;
        }
    }
    assert_eq!(ci, 49);
    for (i, (c, err)) in [
        (
            json!({"capabilities":null}),
            "openai_codex capabilities must be an object",
        ),
        (
            json!({"capabilities":{"unknown_kind":false}}),
            "unknown openai_codex capability unknown_kind",
        ),
        (
            json!({"stream_error_fallback":true}),
            "openai_codex does not support stream_error_fallback",
        ),
    ]
    .into_iter()
    .enumerate()
    {
        assert_eq!(codex_prefix(c.clone()).unwrap_err().to_string(), err);
        emit("codex-invalid", i, &c, err, "");
    }
    for (i, stream) in [false, true].into_iter().enumerate() {
        let c = go_transport(stream);
        let p = Profile::from_provider_config(&c).unwrap();
        assert!(
            !p.capabilities.supports_compaction
                && p.capabilities.supports_image_input
                && p.capabilities.supports_parallel_tool_calls
                && p.capabilities.supports_reasoning_config
        );
        assert_eq!(c["stream"], json!(stream));
        emit("go", i, &c, &format!("{p:?}"), "");
    }
}
