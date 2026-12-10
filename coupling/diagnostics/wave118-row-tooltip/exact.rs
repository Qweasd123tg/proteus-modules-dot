
mod before {
    use super::*;
    pub(crate) fn list(row: &Row) -> (Option<String>, Option<String>) {
        let additional = |hint: &str| {
            let hint = hint.trim();
            !hint.is_empty()
                && hint != row.label.trim()
                && !row.meta.iter().any(|part| hint == part.trim())
        };
        let hint = row.hint.clone().filter(|hint| additional(hint));
        let detail = row.hint_detail.clone().filter(|hint| additional(hint));
        (hint, detail)
    }
    pub(crate) fn tree(row: &Row) -> Option<SharedString> {
        let hint = row.hint.clone().filter(|hint| {
            let hint = hint.trim();
            !hint.is_empty() && hint != row.label.trim() && hint != row.detail.trim()
        });
        hint.map(SharedString::from)
    }
}

mod after {
    use super::*;
    pub(crate) fn list(row: &Row) -> (Option<SharedString>, Option<SharedString>) {
        let additional = |hint: &str| {
            let hint = hint.trim();
            !hint.is_empty()
                && hint != row.label.trim()
                && !row.meta.iter().any(|part| hint == part.trim())
        };
        let hint = row
            .hint
            .as_deref()
            .filter(|hint| additional(hint))
            .map(SharedString::from);
        let detail = row
            .hint_detail
            .as_deref()
            .filter(|hint| additional(hint))
            .map(SharedString::from);
        (hint, detail)
    }
    pub(crate) fn tree(row: &Row) -> Option<SharedString> {
        let hint = row.hint.as_deref().filter(|hint| {
            let hint = hint.trim();
            !hint.is_empty() && hint != row.label.trim() && hint != row.detail.trim()
        });
        hint.map(SharedString::from)
    }
}
