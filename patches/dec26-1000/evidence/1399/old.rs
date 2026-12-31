fn measure_label_width(label: &str, limit: Pixels, mut measure: impl FnMut(&str) -> Pixels) -> Pixels {
    let widest = label.lines().try_fold(px(0.), |width, line| {
        if width >= limit || line.len() > 1024 {
            return Err(limit);
        }
        Ok(width.max(measure(line)))
    });
    widest.unwrap_or_else(|limit| limit)
}
