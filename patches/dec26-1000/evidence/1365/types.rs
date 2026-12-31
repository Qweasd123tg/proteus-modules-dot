#[derive(Clone, PartialEq)]
pub struct Choice<T, S = SharedString> {
    pub label: S,
    pub value: T,
    pub selected: bool,
    pub group: Option<S>,
}

#[derive(Debug, PartialEq, Eq)]
struct MatchedChoice {
    option: usize,
    row: usize,
}

