use serde::Serialize;
use serde_json::{Map, Value};
use anyhow::Result;
use super::{encoded_json_string,encoded_byte_budget::EncodedByteBudget};
const SNAPSHOT_SIZE_OVERFLOW: &str = "HTTP snapshot size overflow";

/// Serialize only the envelope once the large string's compact byte charge
/// is known. Use serde for keys, other strings and arbitrary nested metadata.
struct ChargedSnapshot<'a> {
    fields: &'a Map<String, Value>,
    key: &'a str,
}

impl Serialize for ChargedSnapshot<'_> {
    fn serialize<S: serde::Serializer>(
        &self,
        serializer: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        static EMPTY: Value = Value::String(String::new());
        serializer.collect_map(
            self.fields
                .iter()
                .map(|(key, value)| (key, if key == self.key { &EMPTY } else { value })),
        )
    }
}

fn large_snapshot_text(fields: &Map<String, Value>) -> Option<(&str, &str)> {
    if fields.len() > 32 {
        return None;
    }
    fields.iter().find_map(|(key, value)| {
        let text = value.as_str()?;
        // The direct count wins on ordinary source and escaped logs. Leave a
        // large plain string to the original writer when a bounded probe
        // does not see escaped bytes. This chooses a path, never a size.
        const MIN_TEXT: usize = 64 * 1024;
        const PROBE: usize = 1024;
        if text.len() < MIN_TEXT {
            return None;
        }
        text.as_bytes()[..PROBE]
            .iter()
            .filter(|&&byte| byte < b' ' || matches!(byte, b'"' | b'\\'))
            .nth(7)
            .is_some()
            .then_some((key.as_str(), text))
    })
}

pub fn response_bytes(value: &Value) -> Result<usize> {
        // Only Reads::tick knows the remaining shared cache budget.
        let mut count = EncodedByteBudget::new(0, usize::MAX, SNAPSHOT_SIZE_OVERFLOW);
        if let Some(fields) = value.as_object()
            && let Some((key, text)) = large_snapshot_text(fields)
        {
            let charge = encoded_json_string::length(text, usize::MAX)
                .ok_or_else(|| std::io::Error::other(SNAPSHOT_SIZE_OVERFLOW))?;
            // serde still writes both quotes around the empty replacement.
            count.charge(charge - 2).map_err(std::io::Error::other)?;
            serde_json::to_writer(&mut count, &ChargedSnapshot { fields, key })?;
        } else {
            serde_json::to_writer(&mut count, value)?;
        }
        Ok(count.bytes())
    }
// Research-only: keep the exact field charge and field ordinal already computed.
// Never accept an application-supplied number or detached witness.
#[derive(Debug,Clone,Copy)]
pub struct Charge { pub total:usize, pub field:Option<(usize,usize)> }
fn indexed_snapshot_text(fields: &Map<String, Value>) -> Option<(usize, &str, &str)> {
    if fields.len() > 32 {
        return None;
    }
    fields.iter().enumerate().find_map(|(index, (key, value))| {
        let text = value.as_str()?;
        // The direct count wins on ordinary source and escaped logs. Leave a
        // large plain string to the original writer when a bounded probe
        // does not see escaped bytes. This chooses a path, never a size.
        const MIN_TEXT: usize = 64 * 1024;
        const PROBE: usize = 1024;
        if text.len() < MIN_TEXT {
            return None;
        }
        text.as_bytes()[..PROBE]
            .iter()
            .filter(|&&byte| byte < b' ' || matches!(byte, b'"' | b'\\'))
            .nth(7)
            .is_some()
            .then_some((index, key.as_str(), text))
    })
}

pub fn response_receipt(value:&Value)->Result<Charge>{
    let mut count=EncodedByteBudget::new(0,usize::MAX,SNAPSHOT_SIZE_OVERFLOW);
    let mut field=None;
    if let Some(fields)=value.as_object() && let Some((index,key,text))=indexed_snapshot_text(fields) {
        let charge=encoded_json_string::length(text,usize::MAX).ok_or_else(||std::io::Error::other(SNAPSHOT_SIZE_OVERFLOW))?;
        field=Some((index,charge));
        count.charge(charge-2).map_err(std::io::Error::other)?;
        serde_json::to_writer(&mut count,&ChargedSnapshot{fields,key})?;
    } else { serde_json::to_writer(&mut count,value)?; }
    Ok(Charge{total:count.bytes(),field})
}
