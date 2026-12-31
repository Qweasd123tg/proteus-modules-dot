pub(super) fn rematch<T>(
    options: &[Choice<T>],
    query: &str,
    previous_query: Option<&str>,
    matches: &mut Vec<MatchedChoice>,
) {
    if previous_query == Some(query) {
        return;
    }
    // Query is already lowercased and trimmed. A literal extension can only
    // add terms or lengthen the final term; every new match matched before.
    // Recalculate section headings from the surviving original option order.
    // For broad results, release the old index and keep the contiguous scan.
    if previous_query.is_some_and(|previous| query.starts_with(previous))
        && matches.len() <= options.len() / 2
    {
        let previous = std::mem::take(matches);
        *matches = matching_choices(
            query,
            previous.into_iter().map(|item| (item.option, &options[item.option])),
        );
    } else {
        *matches = Vec::new();
        *matches = matching(options, query);
    }
}

pub(super) fn matching<T>(options: &[Choice<T>], query: &str) -> Vec<MatchedChoice> {
    matching_choices(query, options.iter().enumerate())
}

fn matching_choices<'a, T: 'a>(
    query: &str,
    choices: impl Iterator<Item = (usize, &'a Choice<T>)>,
) -> Vec<MatchedChoice> {
    let terms: Vec<_> = query.split_whitespace().collect();
    let mut matches = Vec::new();
    let mut row = 0;
    let mut previous_group = None;
    // Identifiers and provider model labels are usually ASCII. Reuse one
    // short filter buffer, without caching a second copy of every label.
    let mut ascii_label = String::new();
    // Consecutive model choices often share a provider name. Only normalize
    // it when a query term is missing from the choice's own label.
    let mut folded_group: Option<(&str, String)> = None;
    for (index, option) in choices {
        let group = option
            .group
            .as_ref()
            .filter(|group| !group.trim().is_empty());
        if !terms.is_empty() {
            let unicode_label;
            let label: &str = if option.label.is_ascii() {
                ascii_label.clear();
                ascii_label.push_str(&option.label);
                ascii_label.make_ascii_lowercase();
                &ascii_label
            } else {
                // Unicode folding can depend on surrounding characters
                // (such as final sigma), so keep whole-string semantics.
                unicode_label = option.label.to_lowercase();
                &unicode_label
            };
            if !terms.iter().all(|term| {
                if label.contains(term) {
                    return true;
                }
                let Some(group) = group.map(SharedString::as_str) else {
                    return false;
                };
                if folded_group.as_ref().is_none_or(|(name, _)| *name != group) {
                    folded_group = Some((group, group.to_lowercase()));
                }
                folded_group
                    .as_ref()
                    .is_some_and(|(_, heading)| heading.contains(term))
            }) {
                continue;
            }
        }
        if group.is_some() && group != previous_group {
            row += 1;
        }
        previous_group = group;
        matches.push(MatchedChoice { option: index, row });
        row += 1;
    }
    matches
}

