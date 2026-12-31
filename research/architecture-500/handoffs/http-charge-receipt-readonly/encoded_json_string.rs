// This is a compact serde_json string charge, not another wire encoder.
// Non-ASCII UTF-8 stays literal, standard escapes cost one extra byte,
// and the other ASCII controls use six bytes ("\\u00xx").
pub(crate) fn length(text: &str, limit: usize) -> Option<usize> {
    let mut spare = limit.checked_sub(text.len())?.checked_sub(2)?;
    // Check in bounded blocks so dense escapes still stop at the budget.
    for chunk in text.as_bytes().chunks(4096) {
        // At most 4096 * 5 extra bytes fit in u16. Comparisons and the
        // narrow reduction let the compiler vectorize over the source.
        let additional: u16 = chunk
            .iter()
            .map(|&b| {
                u16::from(b < 0x20) * 5
                    - u16::from(b.wrapping_sub(8) <= 5 && b != 11) * 4
                    + u16::from(b == b'"' || b == b'\\')
            })
            .sum();
        spare = spare.checked_sub(usize::from(additional))?;
    }
    Some(limit - spare)
}
