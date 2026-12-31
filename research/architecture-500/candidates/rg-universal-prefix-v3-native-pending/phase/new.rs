// Exact source-linked planning + admitted-path-filter phase. Native test
// fixture covers actual rg stdout/parser; this executable excludes JSON,
// subprocess, and counters from timing. Closure body/cache are copied intact.
use crate::query::SearchQuery;
use std::{path::{Component, Path, PathBuf}, process::{Command, Stdio}};
fn prepare_rg_command(query: &mut SearchQuery) -> Command {
    let (command, universal_prefix) = build_rg_command(query);
    if universal_prefix {
        // The root walk actually reached a literal prefix that normalizes
        // to empty, so the admitted OR predicate matches every path.
        // Keep the list length (and allocation) to preserve the existing
        // per-path verdict cache policy. Only the first predicate need run.
        query.starts_with[0].clear();
    }
    command
}

fn build_rg_command(query: &SearchQuery) -> (Command, bool) {
    let mut command = Command::new("rg");
    command.arg("--json").arg("--max-filesize").arg("1M");
    // All suffixes form an OR predicate. If any literal cannot be narrowed
    // safely with a glob, scan all candidates and retain the exact postfilter.
    if let Some(globs) = query
        .ends_with
        .iter()
        .map(|suffix| suffix_glob(suffix))
        .collect::<Option<Vec<_>>>()
    {
        for glob in globs {
            command.arg("--glob").arg(glob);
        }
    }
    command.arg("--").arg(&query.text);
    let (roots, universal_prefix) = search_roots(query);
    for root in roots {
        command.arg(root);
    }
    command.current_dir(&query.cwd).stdin(Stdio::null());
    (command, universal_prefix)
}

fn existing_search_directory(cwd: &Path, root: &Path) -> bool {
    #[cfg(test)]
    ROOT_DIR_PROBES.update(|probes| probes + 1);
    cwd.join(root).is_dir()
}

fn search_roots(query: &SearchQuery) -> (Vec<PathBuf>, bool) {
    let candidates = query.starts_with.iter().filter_map(|prefix| {
        let (path, universal_prefix) = safe_relative_root(prefix)?;
        // A prefix is a predicate, not necessarily an existing path.
        // Only a trailing slash permits narrowing to that directory;
        // otherwise siblings with the same filename prefix also match.
        let mut root = if prefix.ends_with('/') {
            path.as_path()
        } else {
            path.parent()?
        };
        while !root.as_os_str().is_empty()
            && root != Path::new(".")
            && !existing_search_directory(&query.cwd, root)
        {
            root = root.parent()?;
        }
        let root = if root.as_os_str().is_empty() {
            PathBuf::from(".")
        } else {
            root.to_path_buf()
        };
        Some((root, universal_prefix))
    });
    let mut roots = std::collections::BTreeSet::new();
    for (root, universal_prefix) in candidates {
        // All subsequent advisory roots are already covered. Only an
        // actual empty-normalizing prefix certifies the literal OR filter,
        // not an ordinary prefix whose advisory parent is the workspace.
        if root == Path::new(".") {
            return (vec![root], universal_prefix);
        }
        roots.insert(root);
    }
    if roots.is_empty() {
        return (vec![PathBuf::from(".")], false);
    }
    // Paths sort by component: all descendants of a retained root precede
    // the next sibling. Only the last retained root can cover this candidate.
    let mut selected = Vec::new();
    for root in roots {
        if selected
            .last()
            .is_none_or(|parent| !root.starts_with(parent))
        {
            selected.push(root);
        }
    }
    (selected, false)
}

fn safe_relative_root(prefix: &str) -> Option<(PathBuf, bool)> {
    let prefix = prefix.trim_start_matches("./");
    let trimmed = prefix.trim_end_matches('/');
    if trimmed.is_empty() || trimmed == "." {
        return Some((PathBuf::from("."), prefix.is_empty()));
    }
    let path = Path::new(trimmed);
    if path.is_absolute() {
        return None;
    }
    if path.components().any(|component| {
        matches!(
            component,
            Component::ParentDir | Component::RootDir | Component::Prefix(_)
        )
    }) {
        return None;
    }
    Some((path.to_path_buf(), false))
}

fn suffix_glob(suffix: &str) -> Option<String> {
    if suffix.is_empty()
        || suffix.contains("..")
        || suffix.contains('/')
        || suffix
            .chars()
            .any(|character| matches!(character, '*' | '?' | '[' | ']' | '{' | '}' | '\\'))
    {
        return None;
    }
    Some(format!("*{suffix}"))
}

fn search_path_matches(query: &SearchQuery, path: &str) -> bool {
    #[cfg(test)]
    PATH_FILTER_CHECKS.with(|checks| checks.set(checks.get() + 1));
    query.matches_path(path)
}

#[inline(never)]
pub fn run(mut query: SearchQuery, paths: &[String]) -> (Command, usize) {
    let command = prepare_rg_command(&mut query);
    let query = &query;
    let cache_paths = query
        .starts_with
        .len()
        .saturating_add(query.ends_with.len())
        >= 8;
    let mut previous_path: Option<(String, bool)> = None;
    let mut accepted = 0;
    for path in paths {
        let path = path.as_str();
        if (|| {
            if cache_paths && path.len() <= 4096 {
                if let Some((previous, matched)) = &previous_path
                    && previous == path
                {
                    return *matched;
                }
                let matched = search_path_matches(query, path);
                let slot = previous_path.get_or_insert_with(|| (String::new(), false));
                slot.0.clear();
                slot.0.push_str(path);
                slot.1 = matched;
                return matched;
            }
            search_path_matches(query, path)
        })() {
            accepted += 1;
            if accepted == query.max_results {
                break;
            }
        }
    }
    (command, accepted)
}
