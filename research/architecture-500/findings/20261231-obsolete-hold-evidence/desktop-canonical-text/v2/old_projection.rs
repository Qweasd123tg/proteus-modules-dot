use super::{Cow,SharedString,old_diff};
const TAB_SPACES: &str = "    ";
pub(super) fn expand_tabs(line: &str) -> Cow<'_, str> {
    if line.as_bytes().contains(&b'\t') {
        Cow::Owned(line.replace('\t', TAB_SPACES))
    } else {
        Cow::Borrowed(line)
    }
}

pub fn display_text(line: &old_diff::Line) -> SharedString {expand_tabs(&line.text).into()}
pub fn raw_display_text(line: &old_diff::Line) -> SharedString {line.text.as_str().into()}
pub fn width_text(line: &old_diff::Line) -> SharedString {
    let mut text = expand_tabs(&line.text);
    if line.no_newline {
        text.to_mut().push_str("  Нет перевода строки");
    }
    let text: SharedString = text.into();
    text
}
