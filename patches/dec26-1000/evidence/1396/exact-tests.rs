use std::sync::{Arc,Weak};
/// The filter is local window state. Keep row indices, never another owner
/// of a table payload. A different accepted row snapshot needs a fresh match.
#[derive(Default)]
struct MatchingRows {
    source: Weak<Vec<Vec<String>>>,
    query: Box<str>,
    indices: Box<[u16]>,
}

impl MatchingRows {
    fn can_cache(rows: usize, query: &str) -> bool {
        // Keep this per visible filtered table small even when everything
        // matches: up to 16 KiB of indices and 1 KiB of normalized query.
        (32..=8192).contains(&rows) && !query.is_empty() && query.len() <= 1024
    }

    fn prepare(&mut self, source: &Arc<Vec<Vec<String>>>, query: String) {
        let same_source = self.source.as_ptr() == Arc::as_ptr(source);
        if same_source && self.query.as_ref() == query {
            return;
        }
        // A cell containing the new normalized query must also contain any
        // previous query contained in it. Never reuse hits for a new snapshot.
        if same_source && !self.query.is_empty() && query.contains(self.query.as_ref()) {
            let mut indices = std::mem::take(&mut self.indices).into_vec();
            indices.retain(|&index| row_matches(&source[usize::from(index)], &query));
            self.indices = indices.into_boxed_slice();
        } else {
            self.indices = source
                .iter()
                .enumerate()
                .filter_map(|(index, row)| row_matches(row, &query).then_some(index as u16))
                .collect();
        }
        if !same_source {
            self.source = Arc::downgrade(source);
        }
        self.query = query.into_boxed_str();
    }
}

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


#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::{MatchingRows, large_ascii_match, row_matches};

    #[test]
    fn matching_rows_follow_the_query_and_the_current_snapshot() {
        assert!(MatchingRows::can_cache(8192, "север"));
        assert!(!MatchingRows::can_cache(8193, "север"));
        assert!(!MatchingRows::can_cache(500, &"я".repeat(513)));
        assert!(!MatchingRows::can_cache(500, ""));
        assert!(!MatchingRows::can_cache(31, "юг"));
        let first = Arc::new(vec![
            vec!["Север".into()],
            vec!["ЮГ".into()],
            vec!["север".into()],
        ]);
        let mut matches = MatchingRows::default();
        matches.prepare(&first, "север".into());
        assert_eq!(matches.indices.as_ref(), &[0, 2]);
        assert_eq!(Arc::strong_count(&first), 1);
        matches.prepare(&first, "юг".into());
        assert_eq!(matches.indices.as_ref(), &[1]);

        let second = Arc::new(vec![vec!["ЮГ".into()], vec!["Север".into()]]);
        matches.prepare(&second, "юг".into());
        assert_eq!(matches.indices.as_ref(), &[0]);
        matches.prepare(&second, "восток".into());
        assert!(matches.indices.is_empty());
        assert_eq!(Arc::strong_count(&second), 1);
    }

    #[test]
    fn narrowing_and_broadening_keep_the_same_order_as_a_full_search() {
        let rows = Arc::new(vec![
            vec!["ФАЙЛЫ на сервере".into()],
            vec!["Серверные настройки".into()],
            vec!["Файлы локально".into()],
            vec!["ΟΣ".into()],
            vec!["ΟΣΑ".into()],
        ]);
        let mut matches = MatchingRows::default();
        for query in [
            "файлы",
            "файлы на",
            "файлы на сервере",
            "файлы",
            "фай",
            "ος",
            "οσα",
        ] {
            matches.prepare(&rows, query.into());
            let all: Vec<_> = rows
                .iter()
                .enumerate()
                .filter_map(|(index, row)| row_matches(row, query).then_some(index as u16))
                .collect();
            assert_eq!(matches.indices.as_ref(), all);
        }

        matches.prepare(&rows, "not found".into());
        assert!(matches.indices.is_empty());
        let replacement = Arc::new(vec![vec!["not found? now yes".into()]]);
        matches.prepare(&replacement, "not found?".into());
        assert_eq!(matches.indices.as_ref(), &[0]);
    }

    #[test]
    fn large_cell_ascii_probe_preserves_budget_and_unicode_fallback() {
        let base = "x".repeat(256 * 1024);
        for start in [0, 4095, 4096, 128 * 1024] {
            let mut cell = base.clone();
            cell.insert_str(start, "NEEDLE");
            assert_eq!(large_ascii_match(&cell, "needle"), Some(true));
            assert_eq!(large_ascii_match(&cell, "missing"), Some(false));
            assert_eq!(large_ascii_match(&cell, "NEEDLE"), None);
            assert!(row_matches(std::slice::from_ref(&cell), "needle"));
            assert!(!row_matches(std::slice::from_ref(&cell), "NEEDLE"));
        }
        let mut cell = base.clone();
        cell.insert_str(4095, &format!("{}B", "A".repeat(1023)));
        assert_eq!(
            large_ascii_match(&cell, &format!("{}b", "a".repeat(1023))),
            Some(true)
        );
        let mut unicode = base.clone();
        unicode.insert_str(1, "Key İ ΟΣ");
        assert_eq!(large_ascii_match(&unicode, "key"), None);
        assert_eq!(large_ascii_match(&unicode, "missing"), None);
        for query in ["key", "i", "ος", "οσ", "missing"] {
            assert_eq!(
                row_matches(std::slice::from_ref(&unicode), query),
                unicode.to_lowercase().contains(query),
            );
        }
        // The last-byte anchor is dense and the match is deliberately past
        // the bounded failed-comparison budget. Full lowercase still finds it.
        let mut repeated = "a".repeat(256 * 1024);
        repeated.insert_str(3000, "BAAAAAAA");
        assert_eq!(large_ascii_match(&repeated, "baaaaaaa"), None);
        assert!(row_matches(&[repeated], "baaaaaaa"));
    }

    #[test]
    fn ascii_miss_proof_checks_late_unicode_and_budget_across_prefix() {
        let mut unicode = "x".repeat(256 * 1024);
        unicode.push_str("Key İ ΟΣ");
        assert_eq!(large_ascii_match(&unicode, "key"), None);
        assert!(row_matches(std::slice::from_ref(&unicode), "key"));

        // Both searches share one failed-comparison budget. The second
        // anchor run must fall back instead of claiming a complete miss.
        let mut dense_tail = "a".repeat(80);
        dense_tail.push_str(&"x".repeat(4096 - 80));
        dense_tail.push_str(&"a".repeat(80));
        dense_tail.push_str("BAAAAAAA");
        dense_tail.push_str(&"x".repeat(256 * 1024));
        assert_eq!(large_ascii_match(&dense_tail, "baaaaaaa"), None);
        assert!(row_matches(&[dense_tail], "baaaaaaa"));

        let pure_ascii = "X".repeat(256 * 1024);
        assert_eq!(large_ascii_match(&pure_ascii, "missing"), Some(false));
        assert!(!row_matches(&[pure_ascii], "missing"));
    }

    #[test]
    fn table_search_matches_any_cell_including_cyrillic() {
        let row = ["grep".into(), "Поиск по файлам".into()];
        assert!(row_matches(&row, ""));
        assert!(row_matches(&row, "grep"));
        assert!(row_matches(&row, "поиск"));
        assert!(!row_matches(&row, "read_file"));
        assert!(row_matches(&["ΟΣ".into()], "ος"));
        assert!(!row_matches(&["ΟΣ".into()], "οσ"));
    }
}
