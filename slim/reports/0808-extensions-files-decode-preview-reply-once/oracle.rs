#[cfg(test)]
#[test]
fn decoded_source_is_sufficient_for_rendering() {
    for mode in [Mode::File, Mode::Source, Mode::Diff, Mode::Other("")] {
        for path in ["source.rs", "тест.MARKDOWN"] {
            for source in [Some("α
β"), Some(""), None] {
                let calls = std::cell::Cell::new(0);
                let output = preview_body(source, || {
                    calls.set(calls.get() + 1);
                    "binary"
                }, path, mode);
                assert_eq!(calls.get(), usize::from(source.is_none()));
                match source {
                    None => assert_eq!(output["text"], "Двоичный файл"),
                    Some("") if mode == Mode::Diff => assert_eq!(output["text"], "Изменений нет"),
                    Some(text) if mode == Mode::Diff => assert_eq!(output["patch"], text),
                    Some(text) if path.ends_with("MARKDOWN") && mode != Mode::Source => {
                        assert_eq!(output["language"], "text/markdown");
                        assert_eq!(output["source"], text);
                    }
                    Some(text) => assert_eq!(output["text"], text),
                }
            }
        }
    }
}
