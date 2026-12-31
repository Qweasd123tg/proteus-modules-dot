fn row_matches(row: &[String], query: &str) -> bool {
    query.is_empty()
        || row.iter().any(|cell| {
            // Avoid a second full scan of long text. Short IDs, counts and
            // paths often need no case mapping at all.
            if cell.len() <= 128
                && cell
                    .bytes()
                    .all(|byte| byte.is_ascii() && !byte.is_ascii_uppercase())
            {
                cell.contains(query)
            } else if cell.len() >= 128 * 1024 {
                large_ascii_match(cell, query)
                    .unwrap_or_else(|| cell.to_lowercase().contains(query))
            } else {
                cell.to_lowercase().contains(query)
            }
        })
}

// An ASCII case-insensitive hit remains a hit under Unicode lowercase.
// A full miss is conclusive only for an entirely ASCII source. Start with
// the cheap prefix, preserve the single failed-comparison budget and use
// the existing Unicode lowercase fallback if that proof is unavailable.
#[inline(never)]
fn large_ascii_match(cell: &str, query: &str) -> Option<bool> {
    const PREFIX: usize = 4096;
    const MAX_QUERY: usize = 1024;
    const VERIFY_BYTES: usize = 1024;
    if query.is_empty()
        || query.len() > MAX_QUERY
        || !query.is_ascii()
        || query.bytes().any(|b| b.is_ascii_uppercase())
    {
        return None;
    }
    let needle = query.as_bytes();
    let end = (PREFIX + needle.len() - 1).min(cell.len());
    let bytes = cell.as_bytes();
    let mut budget = VERIFY_BYTES;
    match ascii_probe(&bytes[..end], needle, &mut budget)? {
        true => Some(true),
        // Keep Unicode fallback for contextual lowercase and expansions.
        false if !cell.is_ascii() => None,
        false if end == cell.len() => Some(false),
        false => ascii_probe(&bytes[PREFIX..], needle, &mut budget),
    }
}

fn ascii_probe(source: &[u8], needle: &[u8], budget: &mut usize) -> Option<bool> {
    if source.len() < needle.len() {
        return Some(false);
    }
    let anchor = needle[needle.len() - 1];
    for start in memchr::memchr2_iter(
        anchor,
        anchor.to_ascii_uppercase(),
        &source[needle.len() - 1..],
    ) {
        if source[start..start + needle.len()].eq_ignore_ascii_case(needle) {
            return Some(true);
        }
        *budget = budget.saturating_sub(needle.len());
        if *budget == 0 {
            return None;
        }
    }
    Some(false)
}
