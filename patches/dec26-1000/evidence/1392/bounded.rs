fn bounded_prefix(text: &str, max_lines: usize, max_bytes: usize) -> (&str, bool) {
    let mut lines = 1;
    for (i, byte) in text.bytes().take(max_bytes.saturating_add(1)).enumerate() {
        if i == max_bytes {
            return (&text[..text.floor_char_boundary(i)], true);
        }
        if byte == b'\n' {
            if lines == max_lines && i + 1 < text.len() {
                return (&text[..i], true);
            }
            lines += 1;
        }
    }
    (text, false)
}

