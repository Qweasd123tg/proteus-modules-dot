use super::{Cow,SharedString,new_diff};
const TAB_SPACES: &str = "    ";
pub(super) fn expand_tabs(line: &str) -> Cow<'_, str> {
    if line.as_bytes().contains(&b'\t') {
        Cow::Owned(line.replace('\t', TAB_SPACES))
    } else {
        Cow::Borrowed(line)
    }
}

pub(super) fn display_text(line: &new_diff::LineText) -> SharedString {
    match line.shared_bytes() {
        Some(text) => match expand_tabs(text) {
            Cow::Borrowed(_) => SharedString::from(text),
            Cow::Owned(expanded) => expanded.into(),
        },
        None => expand_tabs(line.as_str()).into(),
    }
}

pub(super) fn raw_display_text(line: &new_diff::LineText) -> SharedString {
    match line.shared_bytes() {
        Some(text) => SharedString::from(text),
        None => line.as_str().into(),
    }
}

pub fn width_text(line: &new_diff::Line) -> SharedString {
    if !line.no_newline {
        return display_text(&line.text);
    }
    let mut text = expand_tabs(&line.text);
    text.to_mut().push_str("  Нет перевода строки");
    text.into()
}
