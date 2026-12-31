extern crate gpui_shared_string as gpui_kit;
use gpui_kit::SharedString;
use std::cell::{OnceCell,RefCell};
use std::sync::{Arc,Weak};
use serde::Deserialize;
enum Width{Source(SharedString),SharedSource(Arc<SharedString>)}
mod format {
pub(super) struct OmittedLines<'a> {
    text: &'a str,
    skip: usize,
}

impl OmittedLines<'_> {
    pub(super) fn count(self) -> usize {
        line_count(self.text).saturating_sub(self.skip)
    }
}

/// Count displayed lines without walking or slicing individual rows.
pub(super) fn line_count(text: &str) -> usize {
    let bytes = text.as_bytes();
    // Match str::lines: CRLF is one ending and a final LF adds no extra row.
    memchr::memchr_iter(b'\n', bytes).count()
        + usize::from(bytes.last().is_some_and(|&byte| byte != b'\n'))
}

/// Let a retained preview reuse the same source's omitted-line count.
pub(super) fn clip_block_counting<'a>(
    text: &'a str,
    max_lines: usize,
    max_bytes: usize,
    remaining: impl FnOnce(OmittedLines<'a>) -> usize,
) -> String {
    let (mut out, cut, tail, skipped) = block_prefix(text, max_lines, max_bytes);
    if cut.is_some() || !tail.is_empty() {
        let partial = cut.is_some_and(|bytes| bytes != 0);
        // A line-limited preview leaves a whole first hidden line. Its
        // presence is already proved by the nonempty tail; skip it lazily
        // so a retained count never scans a huge line just to discard it.
        let skip = if cut.is_none() { 1 } else { skipped };
        let rest = remaining(OmittedLines { text: tail, skip }) + usize::from(!partial);
        if rest == 0 {
            out.truncate(out.trim_end().len());
            out.push_str("\n… Текст обрезан");
            return out;
        }
        if partial {
            out.push_str("\n… Текст обрезан · ");
        }
        out.push_str(&format!("Ещё строк: {rest}"));
        return out;
    }
    out.truncate(out.trim_end().len());
    out
}

/// Normalize line endings and stop at the same UTF-8 boundary in both views.
/// On a long line the returned tail still starts at that line; the caller
/// can lazily skip it, so a cached count never scans its unrendered bytes.
fn block_prefix(
    input: &str,
    max_lines: usize,
    max_bytes: usize,
) -> (String, Option<usize>, &str, usize) {
    block_prefix_after(String::new(), input, max_lines, max_bytes)
}

fn block_prefix_after(
    mut out: String,
    mut input: &str,
    max_lines: usize,
    max_bytes: usize,
) -> (String, Option<usize>, &str, usize) {
    for _ in 0..max_lines {
        if input.is_empty() {
            break;
        }
        let room = max_bytes.saturating_sub(out.len());
        // One extra byte for CR, another for LF.
        let inspect = input.len().min(room.saturating_add(2));
        let end = memchr::memchr(b'\n', &input.as_bytes()[..inspect]);
        let (line, rest) = if let Some(end) = end {
            let line = &input[..end];
            (line.strip_suffix('\r').unwrap_or(line), &input[end + 1..])
        } else if inspect == input.len() && input.len() <= room.saturating_add(1) {
            (input, "")
        } else {
            let cut = input.floor_char_boundary(room);
            out.push_str(&input[..cut]);
            return (out, Some(cut), input, 1);
        };
        input = rest;
        if out.len() > max_bytes || line.len() > room {
            let cut = line.floor_char_boundary(room);
            out.push_str(&line[..cut]);
            return (out, Some(cut), input, 0);
        }
        out.push_str(line);
        out.push('\n');
    }
    (out, None, input, 0)
}


}
const PEEK_LINES: usize = 12;
const PEEK_BYTES: usize = 2_000;
const FULL_LINES: usize = 400;
const FULL_BYTES: usize = 40_000;

// Short visible sources keep the original native string. Large fences share
// the accepted node's complete source; only the bounded preview is formatted.
#[derive(Clone)]
enum PlainSource {
    Short(SharedString),
    Long(Arc<String>),
}
impl PlainSource {
    fn new(source: &Arc<String>) -> Self {
        if source.len() <= PEEK_BYTES {
            Self::Short(SharedString::from(source.as_str()))
        } else {
            Self::Long(Arc::clone(source))
        }
    }
    fn as_str(&self) -> &str {
        match self {
            Self::Short(source) => source.as_str(),
            Self::Long(source) => source.as_str(),
        }
    }
    fn copy(&self) -> SharedString {
        match self {
            Self::Short(source) => source.clone(),
            Self::Long(source) => SharedString::from(source.as_str()),
        }
    }
    fn adopt(&mut self, source: &Arc<String>) -> bool {
        if matches!(self, Self::Long(current) if Arc::ptr_eq(current, source)) {
            return false;
        }
        let changed = self.as_str() != source.as_str();
        if changed || matches!(self, Self::Long(_)) {
            *self = Self::new(source);
        }
        changed
    }
}
struct Plain {
    source: PlainSource,
    // The full endpoint always uses the same limits; count its hidden tail
    // once for this source, not on every open or animating redraw.
    remaining_lines: OnceCell<usize>,
    // The width cache already owns the presented text while it is mounted.
    // Keep only a weak pointer to its outer owner, not to the string's
    // allocation, so an offscreen fence cannot retain another preview.
    expanded_preview: RefCell<Weak<SharedString>>,
    open: bool,
}

impl Plain {
    fn new(source: &Arc<String>) -> Self {
        Self {
            source: PlainSource::new(source),
            remaining_lines: OnceCell::new(),
            expanded_preview: RefCell::new(Weak::new()),
            open: false,
        }
    }

    fn set_source(&mut self, source: &Arc<String>) {
        if self.source.adopt(source) {
            self.remaining_lines.take();
            *self.expanded_preview.get_mut() = Weak::new();
        }
    }

    fn full_preview(&self) -> String {
        format::clip_block_counting(self.source.as_str(), FULL_LINES, FULL_BYTES, |tail| {
            *self.remaining_lines.get_or_init(|| tail.count())
        })
    }

    fn expanded_text(&self) -> Arc<SharedString> {
        let mut cached = self.expanded_preview.borrow_mut();
        if let Some(preview) = cached.upgrade() {
            return preview;
        }
        let preview = Arc::new(self.full_preview().into());
        *cached = Arc::downgrade(&preview);
        preview
    }

    fn shown_text(
        &self,
        expanded: bool,
        collapsed: impl FnOnce() -> SharedString,
    ) -> (SharedString, Width) {
        if expanded {
            let preview = self.expanded_text();
            (preview.as_ref().clone(), Width::SharedSource(preview))
        } else {
            *self.expanded_preview.borrow_mut() = Weak::new();
            let preview = collapsed();
            (preview.clone(), Width::Source(preview))
        }
    }

}
fn bounded_prefix(text: &str, max_lines: usize, max_bytes: usize) -> (&str, bool) {
    let mut lines = 1;
    for (i, byte) in text.bytes().take(max_bytes.saturating_add(1)).enumerate() {
        if i == max_bytes {
            return (&text[..text.floor_char_boundary(i)], true);
        }
        if byte == b'\n' {
            if lines == max_lines && i + 1 < text.len() {
                return (&text[..i], true);
            }
            lines += 1;
        }
    }
    (text, false)
}

#[cfg(test)]
mod tests {
    use super::{PEEK_BYTES, PEEK_LINES, Plain, PlainSource, bounded_prefix};
    use std::sync::Arc;

    #[test]
    fn full_preview_counts_once_and_recounts_only_for_new_source() {
        let mut first = Arc::new("abc  🦀\r\n".repeat(500));
        let mut block = Plain::new(&first);
        assert_eq!(block.remaining_lines.get(), None);
        assert!(block.full_preview().ends_with("Ещё строк: 100"));
        assert_eq!(block.remaining_lines.get(), Some(&99));

        block.set_source(&first);
        assert_eq!(block.remaining_lines.get(), Some(&99));
        Arc::make_mut(&mut first).push_str("последняя строка");
        block.set_source(&first);
        assert_eq!(block.remaining_lines.get(), None);
        assert!(block.full_preview().ends_with("Ещё строк: 101"));

        block.set_source(&Arc::new("short\r\nblock\n".into()));
        assert_eq!(block.full_preview(), "short\nblock");
        assert_eq!(block.remaining_lines.get(), None);
    }

    #[test]
    fn expanded_preview_shares_normalized_text_without_retaining_offscreen_bytes() {
        use super::Width;
        use gpui_kit::SharedString;

        let source = Arc::new(("row 🦀 ".repeat(32) + "\r\n").repeat(500));
        let mut block = Plain::new(&source);
        let expected = block.full_preview();
        let (shown, width) = block.shown_text(true, || unreachable!());
        let Width::SharedSource(owner) = width else {
            panic!("expanded width must keep the presentation owner");
        };
        assert_eq!(shown.as_ref(), expected);
        assert_eq!(block.source.as_str(), source.as_str());
        // The element and keyed width cache own the same presentation.
        let (again, width) = block.shown_text(true, || unreachable!());
        let Width::SharedSource(again_owner) = width else { unreachable!() };
        assert!(Arc::ptr_eq(&owner, &again_owner));
        assert_eq!(shown.as_ptr(), again.as_ptr());

        block.set_source(&source);
        assert!(Arc::ptr_eq(&owner, &block.expanded_text()));
        let count = *block.remaining_lines.get().unwrap();
        // A width state released offscreen drops the outer owner; the
        // fence may remain open without retaining its normalized preview.
        drop(owner);
        drop(again_owner);
        assert!(block.expanded_preview.borrow().upgrade().is_none());
        let reopened = block.expanded_text();
        assert_eq!(reopened.as_ref().as_ref(), expected);
        assert_ne!(shown.as_ptr(), reopened.as_ptr());

        let (collapsed, width) = block.shown_text(false, || SharedString::from("peek"));
        assert_eq!(collapsed.as_ref(), "peek");
        assert!(matches!(width, Width::Source(_)));
        assert!(block.expanded_preview.borrow().upgrade().is_none());
        assert_eq!(block.remaining_lines.get(), Some(&count));

        let changed = Arc::new("new row\n".repeat(600));
        block.set_source(&changed);
        assert!(block.expanded_preview.borrow().upgrade().is_none());
        assert!(block.remaining_lines.get().is_none());
        assert_eq!(block.source.as_str(), changed.as_str());
        let replacement = block.expanded_text();
        assert_eq!(replacement.as_ref().as_ref(), block.full_preview());
        assert_ne!(replacement.as_ref().as_ref(), shown.as_ref());
    }

    #[test]
    fn preview_omits_only_the_final_cursor_row_and_preserves_full_copy_source() {
        let source = ["row"; PEEK_LINES].join("\n") + "\n";
        assert_eq!(
            bounded_prefix(&source, PEEK_LINES, PEEK_BYTES),
            (source.as_str(), false)
        );
        let long = source.clone() + "last row\n";
        let (prefix, clipped) = bounded_prefix(&long, PEEK_LINES, PEEK_BYTES);
        assert!(clipped);
        assert_eq!(prefix.lines().count(), PEEK_LINES);
        let plain = Plain::new(&Arc::new(long.clone()));
        assert_eq!(plain.source.as_str(), long.as_str());
    }

    #[test]
    fn preview_bounds_multibyte_and_very_long_single_lines() {
        for source in ["я".repeat(1_000_000), "🚀".repeat(500_000)] {
            let (prefix, clipped) = bounded_prefix(&source, PEEK_LINES, 1_999);
            assert!(clipped);
            assert!(prefix.len() <= 1_999);
            assert!(source.is_char_boundary(prefix.len()));
            assert_eq!(prefix.as_ptr(), source.as_ptr());
        }
        assert!(!bounded_prefix(&"a".repeat(PEEK_BYTES), PEEK_LINES, PEEK_BYTES).1);
        assert!(bounded_prefix(&"a".repeat(PEEK_BYTES + 1), PEEK_LINES, PEEK_BYTES).1);
    }

    #[test]
    fn retained_snapshot_edits_keep_disclosure_and_complete_source() {
        let mut plain = Plain::new(&Arc::new("before".into()));
        plain.open = true;
        plain.set_source(&Arc::new("after\n\n".into()));
        assert!(plain.open);
        assert_eq!(plain.source.as_str(), "after\n\n");
        // SharedString may inline short values; use a heap-backed snapshot
        // when checking that an unchanged update keeps its shared allocation.
        let long = Arc::new("after".repeat(100) + "\n\n");
        plain.set_source(&long);
        let snapshot = plain.source.clone();
        plain.set_source(&long);
        assert!(plain.open);
        assert_eq!(plain.source.as_str(), long.as_str());
        assert_eq!(plain.source.as_str().as_ptr(), snapshot.as_str().as_ptr());
    }

    #[test]
    fn large_accepted_source_adopts_equal_revision_and_preserves_stale_copy() {
        let source = Arc::new("row 🦀\r\n".repeat(3000));
        let mut plain = Plain::new(&source);
        assert!(matches!(&plain.source, PlainSource::Long(current) if Arc::ptr_eq(current, &source)));
        let old_copy = plain.source.clone();
        let first = plain.expanded_text();
        let count = *plain.remaining_lines.get().unwrap();
        plain.open = true;
        let equal = Arc::new(source.as_str().to_owned());
        plain.set_source(&equal);
        assert!(matches!(&plain.source, PlainSource::Long(current) if Arc::ptr_eq(current, &equal)));
        assert!(Arc::ptr_eq(&first, &plain.expanded_text()));
        assert_eq!(plain.remaining_lines.get(), Some(&count));
        assert!(plain.open);
        let changed = Arc::new("replacement\r\n".repeat(3000));
        plain.set_source(&changed);
        assert_eq!(old_copy.copy().as_str(), source.as_str());
        assert_eq!(plain.source.copy().as_str(), changed.as_str());
        assert!(plain.remaining_lines.get().is_none());
        assert!(plain.expanded_preview.borrow().upgrade().is_none());
        assert!(plain.open);
    }
}

mod old_node {use super::*;include!("old-node.rs"); pub(super) fn text(s:&str)->Result<String,serde_json::Error>{let Node::Code{text,..}=serde_json::from_str(s)?;Ok(text)} pub(super) fn value(v:serde_json::Value)->Result<String,serde_json::Error>{let Node::Code{text,..}=serde_json::from_value(v)?;Ok(text)} }
mod new_node {use super::*;include!("new-node.rs"); pub(super) fn text(s:&str)->Result<Arc<String>,serde_json::Error>{let Node::Code{text,..}=serde_json::from_str(s)?;Ok(text)} pub(super) fn value(v:serde_json::Value)->Result<Arc<String>,serde_json::Error>{let Node::Code{text,..}=serde_json::from_value(v)?;Ok(text)} }
#[test] fn tagged_node_wire_and_copy_equivalence() {
  let samples=["".to_owned(),"a".repeat(2000),"🦀".repeat(501),"a \n\r\t\"\\模型".repeat(8000),"abc\0\u{2028}\r\n".repeat(300)," \r\n ".repeat(1000)];
  for sample in samples{
    for (embedded,language) in [(true,""),(false,"rust"),(true,"text/plain")]{let v=serde_json::json!({"type":"code","id":"x","text":sample,"language":language,"embedded":embedded,"height":4.0,"wrap":false});let raw=v.to_string();let a=old_node::text(&raw).unwrap();let b=new_node::text(&raw).unwrap();assert_eq!(a,b.as_str());assert_eq!(a,old_node::value(v.clone()).unwrap());assert_eq!(a,new_node::value(v).unwrap().as_str());let p=Plain::new(&b);assert_eq!(p.source.copy().as_str(),sample);let (prefix,_)=bounded_prefix(&a,PEEK_LINES,PEEK_BYTES);assert!(prefix.len()<=PEEK_BYTES);assert_eq!(p.source.as_str(),sample); }
  }
  for raw in [r#"{"type":"code","id":"q","language":"rust"}"#,r#"{"type":"code","id":"q","text":null,"language":"rust"}"#,r#"{"type":"code","id":"q","text":1,"language":"rust"}"#,r#"{"type":"code","id":"q","text":"a","text":"b","language":"rust"}"#,r#"{"type":"code","id":"q","text":"a","language":"rust","new":true}"#]{assert_eq!(old_node::text(raw).unwrap_err().to_string(),new_node::text(raw).unwrap_err().to_string());}
}
