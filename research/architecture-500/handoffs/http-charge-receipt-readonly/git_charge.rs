use serde_json::Value;
use super::{encoded_byte_budget::EncodedByteBudget,encoded_json_string::length as encoded_patch_string};
pub(crate) fn encoded_bytes(value: &impl serde::Serialize, limit: usize) -> Option<usize> {
    let mut counter = EncodedByteBudget::new(0, limit, "JSON size limit exceeded");
    serde_json::to_writer(&mut counter, value).ok()?;
    Some(counter.bytes())
}

pub fn encoded_patch_response_bytes(
    value: &Value,
    limit: usize,
    cached_patch: &mut Option<usize>,
) -> Option<usize> {
    let fields = value.as_object();
    let Some(fields) = fields.filter(|fields| fields.get("patch").is_some_and(Value::is_string))
    else {
        return encoded_bytes(value, limit);
    };
    // Account for compact object punctuation, then encode each member once.
    // The patch charge also serves the page budget: quotes, escapes and
    // UTF-8 bytes are identical to the same string in a widget.
    let mut budget = EncodedByteBudget::new(0, limit, "JSON size limit exceeded");
    budget
        .charge(2 + fields.len() + fields.len().saturating_sub(1))
        .ok()?;
    let mut measured = *cached_patch;
    for (key, value) in fields {
        serde_json::to_writer(&mut budget, key).ok()?;
        if key == "patch" {
            let bytes = match measured {
                Some(bytes) => bytes,
                None => encoded_patch_string(value.as_str()?, limit - budget.bytes())?,
            };
            budget.charge(bytes).ok()?;
            measured = Some(bytes);
        } else {
            serde_json::to_writer(&mut budget, value).ok()?;
        }
    }
    *cached_patch = measured;
    Some(budget.bytes())
}

