use std::{
    error::Error,
    io::{self, Read, Write},
};

use proteus_content_types::{ToolContent, ToolResult};

const MAX_INPUT: u64 = 65_536;

fn require(ok: bool, message: &'static str) -> io::Result<()> {
    if ok {
        Ok(())
    } else {
        Err(io::Error::new(io::ErrorKind::InvalidData, message))
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    let [mode] = args.as_slice() else {
        return Err("use one mode: accepted or refused".into());
    };
    let mut input = Vec::new();
    io::stdin().lock().take(MAX_INPUT + 1).read_to_end(&mut input)?;
    require(input.len() as u64 <= MAX_INPUT, "content witness input limit")?;
    let result: ToolResult = serde_json::from_slice(&input)?;
    require(result.call_id == "external-author-case-call", "unexpected CallId")?;
    require(result.output.is_empty(), "unexpected visible output")?;

    match (mode.as_str(), result.content.as_slice()) {
        (
            "accepted",
            [
                ToolContent::Text { text },
                ToolContent::Json { value },
                ToolContent::Image { mime_type: image_type, data: image },
                ToolContent::Binary { mime_type: binary_type, data: binary },
            ],
        ) => {
            require(result.ok && result.error.is_none(), "expected accepted result")?;
            require(text == "строка\nβ", "text changed")?;
            require(*value == serde_json::json!({"rows": [1, null, true]}), "JSON changed")?;
            require(image_type == "image/png" && !image.is_empty(), "image changed")?;
            require(binary_type == "application/octet-stream" && binary == "AAF//w==", "binary changed")?;
            require(
                result.metadata == serde_json::json!({"fixture": {"kind": "external-author"}}),
                "metadata changed",
            )?;
        }
        ("refused", []) => require(
            !result.ok
                && result.error.as_deref() == Some("synthetic domain refusal")
                && result.metadata.is_null(),
            "expected typed domain refusal",
        )?,
        _ => return Err("expected four ordered content variants, or typed refusal".into()),
    }

    // Only the typed payload is emitted; no SDK, process envelope or adapter.
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, &result)?;
    out.write_all(b"\n")?;
    Ok(())
}
