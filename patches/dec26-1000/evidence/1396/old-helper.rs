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
            } else if cell.len() >= 128 * 1024 && early_ascii_match(cell, query) {
                true
            } else {
                cell.to_lowercase().contains(query)
            }
        })
}

// A normalized ASCII query found in the original bytes with ASCII case
// folding stays a match under Unicode lowercase. Otherwise keep the full
// search, including contextual lowercase and expansions. Bound the probe
// to the first 4096 starts and the failed comparisons, so long misses do
// not gain another full pass or a quadratic search.
#[inline(never)]
fn early_ascii_match(cell: &str, query: &str) -> bool {
    const PREFIX: usize = 4096;
    const MAX_QUERY: usize = 1024;
    const VERIFY_BYTES: usize = 1024;
    if query.is_empty()
        || query.len() > MAX_QUERY
        || !query.is_ascii()
        || query.bytes().any(|b| b.is_ascii_uppercase())
    {
        return false;
    }
    let needle = query.as_bytes();
    let end = (PREFIX + needle.len() - 1).min(cell.len());
    if end < needle.len() {
        return false;
    }
    let source = &cell.as_bytes()[..end];
    let anchor = needle[needle.len() - 1];
    let mut budget = VERIFY_BYTES;
    for start in memchr::memchr2_iter(
        anchor,
        anchor.to_ascii_uppercase(),
        &source[needle.len() - 1..],
    ) {
        if source[start..start + needle.len()].eq_ignore_ascii_case(needle) {
            return true;
        }
        budget = budget.saturating_sub(needle.len());
        if budget == 0 {
            break;
        }
    }
    false
}

