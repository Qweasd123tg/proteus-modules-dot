use proteus_extension::{Value,ValueExt};
use super::git_charge::encoded_bytes;
/// The page counter and its published file list serialize the same fields.
#[derive(serde::Serialize)]
pub(super) struct FileHeader<'a> {
    path: &'a str,
    status: &'a str,
    message: Option<&'a str>,
}

impl From<FileHeader<'_>> for Value {
    fn from(header: FileHeader<'_>) -> Self {
        serde_json::to_value(header).expect("file header contains only strings and null")
    }
}

// The diff response owns its path, while status comes from the file list.
pub(super) fn file_header<'a>(
    path: &'a str,
    entry: &'a Value,
    message: Option<&'a str>,
) -> FileHeader<'a> {
    FileHeader {
        path,
        status: entry.str("status"),
        message,
    }
}

pub(super) fn diff_info<'a>(data: &'a Value, entry: Option<&'a Value>) -> FileHeader<'a> {
    let message = match data.str("kind") {
        "binary" => Some("Двоичный файл"),
        "too_large" => Some("Diff превышает предел 512 КБ"),
        "unavailable" => Some("Diff недоступен"),
        _ => None,
    };
    file_header(data.str("path"), entry.unwrap_or(&Value::Null), message)
}

pub(super) fn fit_header(left: usize, header: &FileHeader<'_>) -> Option<usize> {
    let left = left.checked_sub(32)?;
    Some(left - encoded_bytes(header, left)?)
}

