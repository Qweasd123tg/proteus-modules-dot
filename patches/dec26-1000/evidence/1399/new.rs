fn measure_label_width(label: &str, limit: Pixels, mut measure: impl FnMut(&str) -> Pixels) -> Pixels {
    const MAX_LINE: usize = 1024;
    let mut remaining = label;
    let mut width = px(0.);
    while !remaining.is_empty() {
        if width >= limit {
            return limit;
        }
        // A line can fit only if its LF occurs within the byte cap plus
        // an optional CR. Do not scan a huge line just to reject it.
        let inspect = remaining.len().min(MAX_LINE + 2);
        let line = if let Some(end) = memchr::memchr(b'\n', &remaining.as_bytes()[..inspect]) {
            let line = &remaining[..end];
            remaining = &remaining[end + 1..];
            line.strip_suffix('\r').unwrap_or(line)
        } else if remaining.len() <= MAX_LINE {
            std::mem::take(&mut remaining)
        } else {
            return limit;
        };
        if line.len() > MAX_LINE {
            return limit;
        }
        width = width.max(measure(line));
    }
    width
}
