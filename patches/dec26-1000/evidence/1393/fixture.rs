#![allow(dead_code)]
use serde_json::Value;use std::io::Write;use opencode_api::generated::SessionInfo;
mod dialogs {pub mod session_list {use opencode_api::generated::SessionInfo;use opencode_util::time;pub fn title(session: &SessionInfo) -> String {
    title_text(session).into_owned()
}

fn title_text(session: &SessionInfo) -> std::borrow::Cow<'_, str> {
    if let Some(title) = &session.title {
        return title.as_str().into();
    }
    let kind = if session.parent_id.is_some() { "Child" } else { "New" };
    let created = time::iso(session.time.created as i64).or_else(|| time::iso(0)).unwrap_or_default();
    format!("{kind} session - {created}").into()
}}}
mod before {use serde_json::Value;pub struct MarkdownExport<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>(pub Value);

impl<'de, const LEVEL: u8, const THINKING: bool, const TOOLS: bool> serde::Deserialize<'de>
    for MarkdownExport<LEVEL, THINKING, TOOLS>
{
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        use serde::de::{MapAccess, SeqAccess, Visitor};
        struct Project<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>;
        impl<'de, const LEVEL: u8, const THINKING: bool, const TOOLS: bool> Visitor<'de> for Project<LEVEL, THINKING, TOOLS> {
            type Value = MarkdownExport<LEVEL, THINKING, TOOLS>;

            fn expecting(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                formatter.write_str("an export JSON value")
            }

            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
                let mut fields = serde_json::Map::new();
                let Some(first) = map.next_key::<String>()? else {
                    return Ok(MarkdownExport(if LEVEL == 2 { Value::Null } else { Value::Object(fields) }));
                };
                // serde_json reserves these first map keys for its special Value
                // representations. Replay through its actual visitor instead of
                // interpreting such an object ourselves (including its errors).
                if matches!(first.as_str(), "$serde_json::private::RawValue" | "$serde_json::private::Number") {
                    let value = <Value as serde::Deserialize>::deserialize(
                        serde::de::value::MapAccessDeserializer::new(FirstKey { first: Some(first), map }),
                    )?;
                    return Ok(MarkdownExport(markdown_full::<LEVEL, THINKING, TOOLS>(value)));
                }
                let mut next = Some(first);
                while let Some(key) = next {
                    // Keep last-value-wins semantics for repeated fields, as Value does.
                    match (LEVEL, key.as_str()) {
                        (0, "data") => {
                            let value = map.next_value::<MarkdownExport<1, THINKING, TOOLS>>()?;
                            fields.insert(key, value.0);
                        }
                        (1, "info") => {
                            fields.insert(key, map.next_value::<Value>()?);
                        }
                        (1, "messages") => {
                            let value = map.next_value::<MarkdownExport<2, THINKING, TOOLS>>()?;
                            fields.insert(key, value.0);
                        }
                        _ => {
                            // Value, not IgnoredAny: discarded fields still undergo the
                            // original parser's number/string/schema-independent validation.
                            map.next_value::<Value>()?;
                        }
                    }
                    next = map.next_key::<String>()?;
                }
                Ok(MarkdownExport(if LEVEL == 2 { Value::Null } else { Value::Object(fields) }))
            }

            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                let mut rows = Vec::new();
                while let Some(row) = seq.next_element::<Value>()? {
                    if LEVEL == 2
                        && let Some(row) = markdown_row::<THINKING, TOOLS>(row)
                    {
                        rows.push(row);
                    }
                }
                Ok(MarkdownExport(if LEVEL == 2 { Value::Array(rows) } else { Value::Null }))
            }

            // The original envelope check, rather than typed decoding, rejects
            // nonobjects and nonarrays. Keep that path for wrong JSON shapes.
            fn visit_bool<E: serde::de::Error>(self, _: bool) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_i64<E: serde::de::Error>(self, _: i64) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_u64<E: serde::de::Error>(self, _: u64) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_f64<E: serde::de::Error>(self, _: f64) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_str<E: serde::de::Error>(self, _: &str) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_unit<E: serde::de::Error>(self) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
        }
        deserializer.deserialize_any(Project::<LEVEL, THINKING, TOOLS>)
    }
}

/// Only the reserved-first-key fallback needs to pass the consumed key back to Value.
struct FirstKey<A> {
    first: Option<String>,
    map: A,
}

impl<'de, A: serde::de::MapAccess<'de>> serde::de::MapAccess<'de> for FirstKey<A> {
    type Error = A::Error;

    fn next_key_seed<K: serde::de::DeserializeSeed<'de>>(&mut self, seed: K) -> Result<Option<K::Value>, A::Error> {
        if let Some(first) = self.first.take() {
            seed.deserialize(serde::de::value::StringDeserializer::<A::Error>::new(first)).map(Some)
        } else {
            self.map.next_key_seed(seed)
        }
    }

    fn next_value_seed<V: serde::de::DeserializeSeed<'de>>(&mut self, seed: V) -> Result<V::Value, A::Error> {
        self.map.next_value_seed(seed)
    }
}

fn markdown_full<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>(mut value: Value) -> Value {
    match LEVEL {
        0 => {
            if let Some(data) = value.get_mut("data") {
                *data = markdown_full::<1, THINKING, TOOLS>(data.take());
            }
        }
        1 => {
            if let Some(rows) = value.get_mut("messages") {
                *rows = markdown_full::<2, THINKING, TOOLS>(rows.take());
            }
        }
        _ => {
            if let Value::Array(rows) = value {
                return Value::Array(rows.into_iter().filter_map(markdown_row::<THINKING, TOOLS>).collect());
            }
        }
    }
    value
}

fn markdown_fields(value: &mut Value, keys: &[&str]) {
    match value {
        Value::Object(fields) => fields.retain(|key, _| keys.contains(&key.as_str())),
        _ => *value = Value::Null,
    }
}

/// Recognize the frequent two-field text shapes without hashing their keys again.
fn markdown_pair(value: &Value) -> Option<(&str, &str, &Value)> {
    let object = value.as_object()?;
    if object.len() != 2 {
        return None;
    }
    let mut fields = object.iter();
    let (a, first) = fields.next()?;
    let (b, second) = fields.next()?;
    if a == "type" {
        Some((first.as_str()?, b, second))
    } else if b == "type" {
        Some((second.as_str()?, a, first))
    } else {
        None
    }
}

/// Remove everything the existing markdown writer ignores. Each row was
/// decoded through Value already, so this does not relax malformed input checks.
fn markdown_row<const THINKING: bool, const TOOLS: bool>(mut row: Value) -> Option<Value> {
    match markdown_pair(&row) {
        Some(("user", "text", _)) => return Some(row),
        Some(("assistant", "content", content)) => {
            if let Some([part]) = content.as_array().map(Vec::as_slice)
                && let Some((kind, "text", _)) = markdown_pair(part)
                && (kind == "text" || THINKING && kind == "reasoning")
            {
                return Some(row);
            }
        }
        _ => {}
    }
    match row["type"].as_str() {
        Some("user") => markdown_fields(&mut row, &["type", "text"]),
        Some("shell") => {
            markdown_fields(&mut row, &["type", "command", "output"]);
            if let Some(output) = row.get_mut("output") {
                markdown_fields(output, &["output"]);
            }
        }
        Some("assistant") => {
            markdown_fields(&mut row, &["type", "content"]);
            let content = row.get_mut("content")?.as_array_mut()?;
            content.retain_mut(|item| {
                match item["type"].as_str() {
                    Some("text") => markdown_fields(item, &["type", "text"]),
                    Some("reasoning") if THINKING => markdown_fields(item, &["type", "text"]),
                    Some("reasoning") => return false,
                    _ if TOOLS => {
                        markdown_fields(item, &["type", "name", "state"]);
                        if let Some(state) = item.get_mut("state") {
                            match state["status"].as_str() {
                                Some("error") => {
                                    markdown_fields(state, &["status", "input", "error"]);
                                    if let Some(error) = state.get_mut("error") {
                                        markdown_fields(error, &["message"]);
                                    }
                                }
                                Some("streaming" | "running") => markdown_fields(state, &["status", "input"]),
                                _ => {
                                    markdown_fields(state, &["status", "input", "content"]);
                                    if let Some(entries) = state.get_mut("content").and_then(Value::as_array_mut) {
                                        for entry in entries {
                                            match entry["type"].as_str() {
                                                Some("text") => markdown_fields(entry, &["type", "text"]),
                                                _ if entry["name"].is_string() => {
                                                    markdown_fields(entry, &["type", "name"])
                                                }
                                                _ => markdown_fields(entry, &["type", "uri"]),
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    _ => return false,
                }
                true
            });
            if content.is_empty() {
                return None;
            }
        }
        _ => return None,
    }
    Some(row)
}

}
mod after {use serde_json::Value;pub struct MarkdownExport<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>(pub Value);

impl<'de, const LEVEL: u8, const THINKING: bool, const TOOLS: bool> serde::Deserialize<'de>
    for MarkdownExport<LEVEL, THINKING, TOOLS>
{
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        use serde::de::{MapAccess, SeqAccess, Visitor};
        struct Project<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>;
        impl<'de, const LEVEL: u8, const THINKING: bool, const TOOLS: bool> Visitor<'de> for Project<LEVEL, THINKING, TOOLS> {
            type Value = MarkdownExport<LEVEL, THINKING, TOOLS>;

            fn expecting(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                formatter.write_str("an export JSON value")
            }

            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
                let mut fields = serde_json::Map::new();
                let Some(first) = map.next_key::<String>()? else {
                    return Ok(MarkdownExport(if matches!(LEVEL, 2 | 4) { Value::Null } else { Value::Object(fields) }));
                };
                // serde_json reserves these first map keys for its special Value
                // representations. Replay through its actual visitor instead of
                // interpreting such an object ourselves (including its errors).
                if matches!(first.as_str(), "$serde_json::private::RawValue" | "$serde_json::private::Number") {
                    let value = <Value as serde::Deserialize>::deserialize(
                        serde::de::value::MapAccessDeserializer::new(FirstKey { first: Some(first), map }),
                    )?;
                    return Ok(MarkdownExport(markdown_full::<LEVEL, THINKING, TOOLS>(value)));
                }
                let mut next = Some(first);
                while let Some(key) = next {
                    // Keep last-value-wins semantics for repeated fields, as Value does.
                    match (LEVEL, key.as_str()) {
                        (0, "data") => {
                            let value = map.next_value::<MarkdownExport<1, THINKING, TOOLS>>()?;
                            fields.insert(key, value.0);
                        }
                        (1, "info") => {
                            fields.insert(key, map.next_value::<Value>()?);
                        }
                        (1, "messages") => {
                            let value = map.next_value::<MarkdownExport<2, THINKING, TOOLS>>()?;
                            fields.insert(key, value.0);
                        }
                        (3, "type" | "text" | "command" | "output" | "content") => {
                            fields.insert(key, map.next_value::<Value>()?);
                        }
                        _ => {
                            // Recursively deserialize rather than IgnoredAny: JSON still
                            // validates strings, number ranges, and reserved Value maps,
                            // without keeping their ordinary arrays, strings or objects.
                            map.next_value::<MarkdownExport<4, THINKING, TOOLS>>()?;
                        }
                    }
                    next = map.next_key::<String>()?;
                }
                Ok(MarkdownExport(if matches!(LEVEL, 2 | 4) { Value::Null } else { Value::Object(fields) }))
            }

            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                if LEVEL == 2 {
                    let mut rows = Vec::new();
                    while let Some(row) = seq.next_element::<MarkdownExport<3, THINKING, TOOLS>>()? {
                        if let Some(row) = markdown_row::<THINKING, TOOLS>(row.0) {
                            rows.push(row);
                        }
                    }
                    Ok(MarkdownExport(Value::Array(rows)))
                } else {
                    while seq.next_element::<MarkdownExport<4, THINKING, TOOLS>>()?.is_some() {}
                    Ok(MarkdownExport(Value::Null))
                }
            }

            // The original envelope check, rather than typed decoding, rejects
            // nonobjects and nonarrays. Keep that path for wrong JSON shapes.
            fn visit_bool<E: serde::de::Error>(self, _: bool) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_i64<E: serde::de::Error>(self, _: i64) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_u64<E: serde::de::Error>(self, _: u64) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_f64<E: serde::de::Error>(self, _: f64) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_str<E: serde::de::Error>(self, _: &str) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
            fn visit_unit<E: serde::de::Error>(self) -> Result<Self::Value, E> {
                Ok(MarkdownExport(Value::Null))
            }
        }
        deserializer.deserialize_any(Project::<LEVEL, THINKING, TOOLS>)
    }
}

/// Only the reserved-first-key fallback needs to pass the consumed key back to Value.
struct FirstKey<A> {
    first: Option<String>,
    map: A,
}

impl<'de, A: serde::de::MapAccess<'de>> serde::de::MapAccess<'de> for FirstKey<A> {
    type Error = A::Error;

    fn next_key_seed<K: serde::de::DeserializeSeed<'de>>(&mut self, seed: K) -> Result<Option<K::Value>, A::Error> {
        if let Some(first) = self.first.take() {
            seed.deserialize(serde::de::value::StringDeserializer::<A::Error>::new(first)).map(Some)
        } else {
            self.map.next_key_seed(seed)
        }
    }

    fn next_value_seed<V: serde::de::DeserializeSeed<'de>>(&mut self, seed: V) -> Result<V::Value, A::Error> {
        self.map.next_value_seed(seed)
    }
}

fn markdown_full<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>(mut value: Value) -> Value {
    match LEVEL {
        0 => {
            if let Some(data) = value.get_mut("data") {
                *data = markdown_full::<1, THINKING, TOOLS>(data.take());
            }
        }
        1 => {
            if let Some(rows) = value.get_mut("messages") {
                *rows = markdown_full::<2, THINKING, TOOLS>(rows.take());
            }
        }
        2 => {
            if let Value::Array(rows) = value {
                return Value::Array(rows.into_iter().filter_map(markdown_row::<THINKING, TOOLS>).collect());
            }
        }
        4 => return Value::Null,
        _ => {}
    }
    value
}

fn markdown_fields(value: &mut Value, keys: &[&str]) {
    match value {
        Value::Object(fields) => fields.retain(|key, _| keys.contains(&key.as_str())),
        _ => *value = Value::Null,
    }
}

/// Recognize the frequent two-field text shapes without hashing their keys again.
fn markdown_pair(value: &Value) -> Option<(&str, &str, &Value)> {
    let object = value.as_object()?;
    if object.len() != 2 {
        return None;
    }
    let mut fields = object.iter();
    let (a, first) = fields.next()?;
    let (b, second) = fields.next()?;
    if a == "type" {
        Some((first.as_str()?, b, second))
    } else if b == "type" {
        Some((second.as_str()?, a, first))
    } else {
        None
    }
}

/// Remove everything the existing markdown writer ignores. Each row was
/// decoded through Value already, so this does not relax malformed input checks.
fn markdown_row<const THINKING: bool, const TOOLS: bool>(mut row: Value) -> Option<Value> {
    match markdown_pair(&row) {
        Some(("user", "text", _)) => return Some(row),
        Some(("assistant", "content", content)) => {
            if let Some([part]) = content.as_array().map(Vec::as_slice)
                && let Some((kind, "text", _)) = markdown_pair(part)
                && (kind == "text" || THINKING && kind == "reasoning")
            {
                return Some(row);
            }
        }
        _ => {}
    }
    match row["type"].as_str() {
        Some("user") => markdown_fields(&mut row, &["type", "text"]),
        Some("shell") => {
            markdown_fields(&mut row, &["type", "command", "output"]);
            if let Some(output) = row.get_mut("output") {
                markdown_fields(output, &["output"]);
            }
        }
        Some("assistant") => {
            markdown_fields(&mut row, &["type", "content"]);
            let content = row.get_mut("content")?.as_array_mut()?;
            content.retain_mut(|item| {
                match item["type"].as_str() {
                    Some("text") => markdown_fields(item, &["type", "text"]),
                    Some("reasoning") if THINKING => markdown_fields(item, &["type", "text"]),
                    Some("reasoning") => return false,
                    _ if TOOLS => {
                        markdown_fields(item, &["type", "name", "state"]);
                        if let Some(state) = item.get_mut("state") {
                            match state["status"].as_str() {
                                Some("error") => {
                                    markdown_fields(state, &["status", "input", "error"]);
                                    if let Some(error) = state.get_mut("error") {
                                        markdown_fields(error, &["message"]);
                                    }
                                }
                                Some("streaming" | "running") => markdown_fields(state, &["status", "input"]),
                                _ => {
                                    markdown_fields(state, &["status", "input", "content"]);
                                    if let Some(entries) = state.get_mut("content").and_then(Value::as_array_mut) {
                                        for entry in entries {
                                            match entry["type"].as_str() {
                                                Some("text") => markdown_fields(entry, &["type", "text"]),
                                                _ if entry["name"].is_string() => {
                                                    markdown_fields(entry, &["type", "name"])
                                                }
                                                _ => markdown_fields(entry, &["type", "uri"]),
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    _ => return false,
                }
                true
            });
            if content.is_empty() {
                return None;
            }
        }
        _ => return None,
    }
    Some(row)
}

}
fn written(write: impl FnOnce(&mut dyn Write) -> std::io::Result<()>) -> Option<String> {
    let mut out = Vec::new();
    write(&mut out).ok()?;
    String::from_utf8(out).ok()
}

/// Writes fields directly into the destination, including large tool output.
fn markdown(mut transcript: Value, thinking: bool, tools: bool, out: &mut dyn Write) -> std::io::Result<()> {
    let mut take = |key| transcript.get_mut(key).map_or(Value::Null, Value::take);
    let info = take("info");
    let messages = take("messages");
    drop(transcript);
    let title = <SessionInfo as serde::Deserialize>::deserialize(&info)
        .map(|info| crate::dialogs::session_list::title(&info))
        .unwrap_or_default();
    let time = |key: &str| locale_string(info["time"][key].as_f64().unwrap_or(f64::NAN));
    write!(
        out,
        "# {title}\n\n**Session ID:** {}\n**Created:** {}\n**Updated:** {}\n\n---\n\n",
        info["id"].as_str().unwrap_or_default(),
        time("created"),
        time("updated"),
    )?;
    drop(info);
    if let Value::Array(messages) = messages {
        let mut has_message = false;
        // The previous rows need not stay resident as a clipboard buffer grows.
        for message in messages {
            write_message_markdown(out, &mut has_message, &message, thinking, tools)?;
        }
    }
    out.write_all(b"\n")
}

#[cfg(test)]
#[test]
fn markdown_export_skips_unselected_rows_without_extra_headings() {
    let transcript = serde_json::json!({
        "info": {"id": "export-me"},
        "messages": [
            {"type": "assistant", "content": [{"type": "reasoning", "text": "not exported"}]},
            {"type": "user", "text": "a \u{1f980}"},
            {"type": "future_message", "text": "not exported"},
            {"type": "assistant", "content": [{"type": "text", "text": "b"}]},
        ]
    });
    let text = written(|out| markdown(transcript, false, false, out)).unwrap();
    assert_eq!(
        text,
        "# \n\n**Session ID:** export-me\n**Created:** Invalid Date\n**Updated:** Invalid Date\n\n---\n\n## User\n\na \u{1f980}\n\n---\n\n## Assistant\n\nb\n"
    );
}

#[cfg(test)]
#[test]
fn markdown_export_projection_preserves_value_validation_and_output() {
    fn rendered<const THINKING: bool, const TOOLS: bool>(raw: &str) {
        fn envelope(mut body: Value) -> Option<Value> {
            body.get_mut("data")
                .filter(|data| {
                    data.get("info").is_some_and(Value::is_object) && data.get("messages").is_some_and(Value::is_array)
                })
                .map(Value::take)
        }
        let previous = <Value as serde::Deserialize>::deserialize(&mut serde_json::Deserializer::from_str(raw));
        let projected = <MarkdownExport<0, THINKING, TOOLS> as serde::Deserialize>::deserialize(
            &mut serde_json::Deserializer::from_str(raw),
        );
        match (previous, projected) {
            (Ok(previous), Ok(projected)) => {
                let render = |body| envelope(body).and_then(|data| written(|out| markdown(data, THINKING, TOOLS, out)));
                assert_eq!(render(previous), render(projected.0), "{raw}");
            }
            (Err(previous), Err(projected)) => {
                assert_eq!(previous.to_string(), projected.to_string(), "{raw}");
            }
            _ => panic!("projected parser disagrees on {raw}"),
        }
    }
    for raw in [
        r#"{"data":{"info":{},"messages":[{"type":"user","text":"hello 🧭","files":[{"uri":"ignored"}]},{"type":"assistant","content":[{"type":"text","text":"answer"},{"type":"reasoning","text":"thought"},{"type":"unknown","name":"tool","state":{"status":"completed","input":{"n":2},"content":[{"type":"file","name":"name","uri":"ignored"},{"type":"file","uri":"visible"},{"type":"text","text":"value"}]}}]}]}}"#,
        r#"{"data":{"messages":[],"info":{},"messages":[{"type":"shell","command":"a","output":{"output":"b","other":3}}]}}"#,
        r#"{"data":{"messages":[{"type":"user","text":"first"}],"info":{}},"data":{"info":{},"messages":[{"type":"assistant","content":[null,{"type":"reasoning","text":"last"}]}]}}"#,
        r#"{"data":{"info":{},"messages":{"$serde_json::private::RawValue":"[{\"type\":\"user\",\"text\":\"raw\"}]"}}}"#,
        r#"{"data":{"info":[],"messages":[]}}"#,
        r#"{"data":{"info":{},"messages":[]},"ignored":1e999}"#,
        r#"{"data":{"info":{},"messages":[]},"ignored":"\ud800"}"#,
        r#"{"data":{"info":{},"messages":[]}} trailing bytes"#,
        r#"{"data":{"info":{},"messages":[]},"unknown":[1,]}"#,
    ] {
        rendered::<true, true>(raw);
        rendered::<true, false>(raw);
        rendered::<false, true>(raw);
        rendered::<false, false>(raw);
    }
}


fn text_value(value: &Value) -> &str {
    value.as_str().unwrap_or_default()
}

fn message_heading(out: &mut dyn Write, has_message: &mut bool, title: &str) -> std::io::Result<()> {
    if *has_message {
        out.write_all(b"\n\n---\n\n")?;
    }
    *has_message = true;
    write!(out, "## {title}\n\n")
}

fn write_message_markdown(
    out: &mut dyn Write,
    has_message: &mut bool,
    message: &Value,
    thinking: bool,
    tools: bool,
) -> std::io::Result<()> {
    match message["type"].as_str() {
        Some("user") => {
            message_heading(out, has_message, "User")?;
            out.write_all(text_value(&message["text"]).as_bytes())
        }
        Some("shell") => {
            message_heading(out, has_message, "Shell")?;
            write!(out, "```\n$ {}\n{}\n```", text_value(&message["command"]), text_value(&message["output"]["output"]),)
        }
        Some("assistant") => {
            let mut visible = message["content"]
                .as_array()
                .into_iter()
                .flatten()
                .filter(|item| match item["type"].as_str() {
                    Some("text") => true,
                    Some("reasoning") => thinking,
                    _ => tools,
                })
                .peekable();
            if visible.peek().is_none() {
                return Ok(());
            }
            message_heading(out, has_message, "Assistant")?;
            for (index, item) in visible.enumerate() {
                if index != 0 {
                    out.write_all(b"\n\n")?;
                }
                match item["type"].as_str() {
                    Some("text") => out.write_all(text_value(&item["text"]).as_bytes())?,
                    Some("reasoning") => write!(out, "_Thinking:_\n\n{}", text_value(&item["text"]))?,
                    _ => write_tool_markdown(out, item)?,
                }
            }
            Ok(())
        }
        _ => Ok(()),
    }
}

fn write_tool_markdown(out: &mut dyn Write, item: &Value) -> std::io::Result<()> {
    let state = &item["state"];
    write!(out, "**Tool: {}**\n\n**Input:**\n```json\n", text_value(&item["name"]))?;
    match state.get("input") {
        Some(Value::String(input)) => out.write_all(input.as_bytes())?,
        Some(input) => serde_json::to_writer_pretty(&mut *out, input)?,
        None => out.write_all(b"undefined")?,
    }
    out.write_all(b"\n```\n\n")?;
    match state["status"].as_str() {
        Some("error") => out.write_all(text_value(&state["error"]["message"]).as_bytes()),
        Some("streaming" | "running") => Ok(()),
        _ => {
            for (index, entry) in state["content"].as_array().into_iter().flatten().enumerate() {
                if index != 0 {
                    out.write_all(b"\n")?;
                }
                let text = match entry["type"].as_str() {
                    Some("text") => text_value(&entry["text"]),
                    _ => entry["name"].as_str().or_else(|| entry["uri"].as_str()).unwrap_or_default(),
                };
                out.write_all(text.as_bytes())?;
            }
            Ok(())
        }
    }
}

fn locale_string(ms: f64) -> String {
    if !ms.is_finite() {
        return "Invalid Date".to_owned();
    }
    opencode_util::time::Zone::Local
        .at(ms as i64)
        .map_or_else(|| "Invalid Date".to_owned(), |date| date.locale_string())
}


use serde::Deserialize;
fn decode<T:serde::de::DeserializeOwned>(bytes:&[u8], repair:bool)->Result<T,String>{
 let parse=|bytes:&[u8]|T::deserialize(&mut serde_json::Deserializer::from_slice(bytes));
 let v=parse(bytes);
 let v=if repair {v.or_else(|error|opencode_api_types::de::well_formed(bytes).map_or(Err(error),|bytes|parse(&bytes)))}else{v};
 v.map_err(|e|e.to_string())
}
fn extract(mut value:Value)->Result<Value,String>{value.get_mut("data").filter(|data|data.get("info").is_some_and(Value::is_object)&&data.get("messages").is_some_and(Value::is_array)).map(Value::take).ok_or("malformed envelope".into())}
fn old<const T:bool,const U:bool>(bytes:&[u8],repair:bool)->Result<Value,String>{extract(decode::<before::MarkdownExport<0,T,U>>(bytes,repair)?.0)}
fn new<const T:bool,const U:bool>(bytes:&[u8],repair:bool)->Result<Value,String>{extract(decode::<after::MarkdownExport<0,T,U>>(bytes,repair)?.0)}
fn render(v:Result<Value,String>,thinking:bool,tools:bool)->Result<String,String>{v.map(|v|written(|out|markdown(v,thinking,tools,out)).unwrap())}
fn check(bytes:&[u8]){
 fn one<const T:bool,const U:bool>(bytes:&[u8],repair:bool){
  let a=render(old::<T,U>(bytes,repair),T,U);let b=render(new::<T,U>(bytes,repair),T,U);
  assert_eq!(a,b,"raw={}, repair={repair}",String::from_utf8_lossy(bytes));
  let baseline=decode::<Value>(bytes,repair).and_then(extract);
  assert_eq!(render(baseline,T,U),b,"baseline raw={}, repair={repair}",String::from_utf8_lossy(bytes));
 }
 for repair in [false,true]{one::<true,true>(bytes,repair);one::<true,false>(bytes,repair);one::<false,true>(bytes,repair);one::<false,false>(bytes,repair);}
}
fn check_all(){
 use serde_json::json;
 for raw in [
 r#"{"data":{"info":{},"messages":[{"files":[{"data":"bytes"}],"type":"user","text":"old","text":"last"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":"[1,2]"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":"not json"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":null},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":"[1]","extra":1},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"first":0,"$serde_json::private::RawValue":"not json"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"$serde_json::private::RawValue":"{\"type\":\"user\",\"text\":\"raw\"}"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"$serde_json::private::RawValue":"{\"type\":\"user\"}","extra":0}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::Number":"not a number"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::Number":1e999},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":1e999,"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":"\ud800","text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":{"a":1,"a":1e999},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":[1,],"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"assistant","type":"user","text":"a","content":[]}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","text":"a","type":"assistant","content":[{"type":"text","text":"b"}]}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":{"a":1,1:2},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[[],null,1,{"type":"shell","output":{"output":"a"},"command":"b"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"assistant","content":[]}]}} trailing ignored"#,
 r#"{"data":{"info":{},"messages":{"$serde_json::private::RawValue":"[{\"type\":\"user\",\"text\":\"a\"}]"}}}"#,
 r#"{"data":{"info":{},"messages":[]}, "unknown":{"$serde_json::private::RawValue":"not json"}}"#,
 ]{check(raw.as_bytes());}
 for depth in 115..=140 {
  for object in [false,true]{
   let nested=if object {"{\"x\":".repeat(depth)+"0"+&"}".repeat(depth)}else{"[".repeat(depth)+"0"+&"]".repeat(depth)};
   for key in ["ignored","files","type"]{
    let raw=format!(r#"{{"data":{{"info":{{}},"messages":[{{"{key}":{nested},"type":"user","text":"a"}}]}}}}"#);
    check(raw.as_bytes());
   }
   let raw=format!(r#"{{"data":{{"info":{{}},"messages":[]}},"ignored":{nested}}}"#); check(raw.as_bytes());
  }
 }
 check(b"{\"data\":{\"info\":{},\"messages\":[{\"type\":\"user\",\"files\":[\"\xff\"],\"text\":\"a\"}]}}");
 let vals=[json!(null),json!(true),json!(12),json!("x🧭"),json!({}),json!([]),json!({"nested":{"arr":[0,false,"ü"]}})];
 let mut count=0;
 for a in &vals{for b in &vals{for c in &vals{
  let raw=json!({"data":{"info":{},"messages":[
  {"type":"user","text":a,"files":[b,c],"metadata":c,"content":null},
  {"type":"shell","command":a,"output":{"output":b,"other":c},"files":c},
  {"type":"assistant","content":[a,{"type":"text","text":b,"meta":c},{"type":"reasoning","text":a},{"type":"tool","name":c,"state":{"status":"error","input":c,"error":{"message":a},"content":[b]}}],"metadata":b},
  {"type":"assistant","content":[{"type":"future_type","state":{"status":"running","input":a,"content":[b]}},{"type":"tool","name":c,"state":{"status":"completed","input":b,"content":[{"type":"text","text":a,"uri":c},{"type":"file","name":b,"uri":a},c]}}],"files":a},
  {"type":a,"text":b,"content":c,"attachments":c}
 ]},"omitted":c}).to_string();check(raw.as_bytes());count+=1;
 }}}
 println!("{} generated + 21 malformed/raw/duplicate + depth corpus, each four flags and repair/no repair",count)
}
fn stat()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find_map(|l|l.strip_prefix("VmHWM:")).unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn ticks()->u64{let stat=std::fs::read_to_string("/proc/thread-self/stat").unwrap();stat[stat.rfind(')').unwrap()+2..].split_whitespace().skip(11).take(2).map(|t|t.parse::<u64>().unwrap()).sum()}
fn main(){
 let a:Vec<_>=std::env::args().collect();if a.len()==1{check_all();return}
 let mode=&a[1];let input=std::fs::read(&a[2]).unwrap();let reps:usize=a[3].parse().unwrap();
 let starting=stat();let cpu=ticks();let t=std::time::Instant::now();let mut parse=0;let mut sum=0;
 for _ in 0..reps{
  let p=std::time::Instant::now();let v=if mode=="old"{old::<false,false>(&input,true)}else{new::<false,false>(&input,true)}.unwrap();parse+=p.elapsed().as_nanos();
  let text=written(|out|markdown(v,false,false,out)).unwrap();sum+=std::hint::black_box(text.len());
 }
 println!("{mode} {} {reps} parse_ns={:.0} total_ns={:.0} ticks={} start_hwm={starting} peak={} checksum={sum}",a[2],parse as f64/reps as f64,t.elapsed().as_nanos() as f64/reps as f64,ticks()-cpu,stat());
}
