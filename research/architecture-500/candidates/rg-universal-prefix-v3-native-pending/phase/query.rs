// Exact pinned Core SearchQuery fields/methods, omit only serde annotations/import.
use std::path::PathBuf;


#[derive(Debug, Clone)]
#[non_exhaustive]
pub struct SearchQuery {
    pub text: String,
    pub cwd: PathBuf,
    pub max_results: usize,
    pub use_case: Option<String>,
    pub starts_with: Vec<String>,
    pub ends_with: Vec<String>,
}

impl SearchQuery {
    pub fn new(text: impl Into<String>, cwd: PathBuf, max_results: usize) -> Self {
        Self {
            text: text.into(),
            cwd,
            max_results,
            use_case: None,
            starts_with: Vec::new(),
            ends_with: Vec::new(),
        }
    }

    pub fn with_use_case(mut self, use_case: impl Into<String>) -> Self {
        self.use_case = Some(use_case.into());
        self
    }

    pub fn with_path_filters(
        mut self,
        starts_with: impl IntoIterator<Item = impl Into<String>>,
        ends_with: impl IntoIterator<Item = impl Into<String>>,
    ) -> Self {
        self.starts_with = starts_with.into_iter().map(Into::into).collect();
        self.ends_with = ends_with.into_iter().map(Into::into).collect();
        self
    }

    pub fn matches_path(&self, path: &str) -> bool {
        (self.starts_with.is_empty()
            || self
                .starts_with
                .iter()
                .any(|prefix| path.starts_with(prefix.trim_start_matches("./"))))
            && (self.ends_with.is_empty()
                || self.ends_with.iter().any(|suffix| path.ends_with(suffix)))
    }
}

