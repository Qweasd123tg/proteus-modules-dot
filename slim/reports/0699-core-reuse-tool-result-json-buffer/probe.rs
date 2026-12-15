use proteus_content_types::{ToolContent as C, ToolResult};
use serde_json::json;
use std::io::{self, Write};

fn expected(r: &ToolResult) -> String {
    if let Some(error) = &r.error {
        if !error.is_empty() {
            return error.clone();
        }
    }
    if !r.output.is_empty() {
        return r.output.clone();
    }
    let mut pieces = vec![];
    for item in &r.content {
        match item {
            C::Text { text } => {
                if !text.is_empty() {
                    pieces.push(text.clone())
                }
            }
            C::Json { value } => pieces.push(serde_json::to_string(value).unwrap()),
            C::Image { mime_type, .. } => pieces.push(format!("[image tool content: {mime_type}]")),
            C::Binary { mime_type, .. } => {
                pieces.push(format!("[binary tool content: {mime_type}]"))
            }
            _ => panic!("unexpected content kind"),
        }
    }
    if pieces.is_empty() {
        return if r.ok {
            "(no output)"
        } else {
            "(tool failed without an error message)"
        }
        .into();
    }
    pieces.join("\n")
}
fn main() {
    let template = [
        C::Text { text: "".into() },
        C::Text {
            text: " \n\t".into(),
        },
        C::Text {
            text: "界🙂e\u{301}\0".into(),
        },
        C::Json {
            value: json!({"b":"\n\t\"\0","a":[false,2.5,"🌳"]}),
        },
        C::Json { value: json!(null) },
        C::Json { value: json!("") },
        C::Image {
            mime_type: "png\n🙂".into(),
            data: "not displayed".into(),
        },
        C::Binary {
            mime_type: "".into(),
            data: "not displayed".into(),
        },
    ];
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut checked = 0;
    let mut bounded = 0;
    for len in 0..=5 {
        for mut key in 0..template.len().pow(len) {
            let mut r = ToolResult::ok("test".into(), "");
            for _ in 0..len {
                r.content.push(template[key % template.len()].clone());
                key /= template.len();
            }
            for (ok, error, raw) in [
                (true, None, ""),
                (false, None, ""),
                (true, Some(""), ""),
                (false, Some(""), "output"),
                (true, Some("err"), "output"),
                (false, Some(" "), ""),
            ] {
                r.ok = ok;
                r.error = error.map(String::from);
                r.output = raw.into();
                let text = expected(&r);
                let got = r.text_or_status();
                let mut bytes = vec![];
                r.write_text_or_status(&mut bytes).unwrap();
                assert_eq!(got, text);
                assert_eq!(bytes, text.as_bytes());
                assert_eq!(got.len(), got.capacity());
                if checked % 23 == 0 {
                    for limit in [0, text.len() / 2, text.len() - 1] {
                        let mut bytes = vec![0; limit];
                        let err = r.write_text_or_status(&mut bytes[..]).unwrap_err();
                        assert_eq!(err.kind(), io::ErrorKind::WriteZero);
                        assert_eq!(bytes, &text.as_bytes()[..limit]);
                        bounded += 1;
                    }
                }
                out.write_all(&(got.len() as u64).to_le_bytes()).unwrap();
                out.write_all(got.as_bytes()).unwrap();
                checked += 1;
            }
        }
    }
    out.flush().unwrap();
    eprintln!("passed {checked}; bounded {bounded}");
}
