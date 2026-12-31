use anyhow::{Context as _, Result};
const MAX_FRAME: usize = 16 * 1024 * 1024;
const FRAME_TOO_LARGE: &str = "сообщение превышает лимит 16 МиБ";
const MEASURE_FAILED: &str = "не удалось измерить сообщение расширения";

pub(super) fn encoded_size(message: &super::Outgoing<'_>) -> Result<usize> {
    let bytes =
        crate::json_size::bounded(message, MAX_FRAME, FRAME_TOO_LARGE).context(MEASURE_FAILED)?;
    Ok(bytes + 1)
}

pub(super) fn encode(message: &super::Outgoing<'_>, size: usize) -> Result<Vec<u8>> {
    let mut bytes = Vec::with_capacity(size);
    serde_json::to_writer(&mut bytes, message).context("не удалось записать JSON расширения")?;
    bytes.push(b'\n');
    debug_assert_eq!(bytes.len(), size);
    Ok(bytes)
}

