type Pixels=f32;fn px(v:f32)->Pixels{v}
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


    #[::core::prelude::v1::test]
    fn bounded_label_width_keeps_exact_lines_and_measurement_order() {
        let mut fixtures = vec![
            String::new(), "\n".into(), "\r".into(), "\r\n".into(),
            "a\r".into(), "a\r\n".into(), "a\n\n".into(),
            "a\r\r\n".into(), "🦀\r\nx".into(), "текст\n".into(),
            "\r\n\r\n".into(), "abc".into(),
        ];
        for n in [1023, 1024, 1025, 1026, 1027] {
            for ending in ["", "\n", "\r", "\r\n", "\nshort", "\r\nnext\r\n"] {
                fixtures.push("x".repeat(n) + ending);
            }
        }
        fixtures.push("🦀".repeat(256) + "\r\n");
        fixtures.push("🦀".repeat(257) + "\r\n");
        fixtures.push("x".repeat(1024 * 1024));
        fixtures.push("x".repeat(1000) + "\r\n" + &"x".repeat(1024 * 1024));
        for label in fixtures {
            for limit in [px(0.), px(1.), px(20.), px(1024.), px(2000.)] {
                let mut expected_lines = Vec::new();
                let expected = label.lines().try_fold(px(0.), |width, line| {
                    if width >= limit || line.len() > 1024 {
                        return Err(limit);
                    }
                    expected_lines.push(line.to_owned());
                    Ok(width.max(px(line.len() as f32)))
                }).unwrap_or_else(|limit| limit);
                let mut actual_lines = Vec::new();
                let actual = measure_label_width(&label, limit, |line| {
                    actual_lines.push(line.to_owned());
                    px(line.len() as f32)
                });
                assert_eq!(actual, expected);
                assert_eq!(actual_lines, expected_lines);
            }
        }
    }

