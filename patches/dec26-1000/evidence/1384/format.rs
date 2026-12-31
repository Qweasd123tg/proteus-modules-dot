pub fn clip_block(text: &str, max_lines: usize, max_bytes: usize) -> String {
    clip_block_counting(text, max_lines, max_bytes, OmittedLines::count)
}

/// Raw suffix of a clipped presentation; a caller can cache its count
/// without walking the source or retaining the rendered preview.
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

