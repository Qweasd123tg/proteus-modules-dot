pub fn disclosure_ranges(
    count: usize,
    mut change: impl FnMut(usize) -> bool,
    mut remeasure: impl FnMut(std::ops::Range<usize>),
) -> bool {
    let mut start = None;
    let mut changed = false;
    for index in 0..count {
        if change(index) {
            start.get_or_insert(index);
            changed = true;
        } else if let Some(start) = start.take() {
            remeasure(start..index);
        }
    }
    if let Some(start) = start {
        remeasure(start..count);
    }
    changed
}
