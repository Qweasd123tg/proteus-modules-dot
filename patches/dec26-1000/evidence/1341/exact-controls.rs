use std::{io::{self,BufRead},ops::ControlFlow};use serde_json::{Value,json};type ProcessModuleError=String;
fn ok_result(call_id:&str,tool:&str,output:String,metadata:Value)->Result<String,String>{
 let mut metadata=match metadata {Value::Object(v)=>v,_=>serde_json::Map::new()};
 metadata.insert("tool".into(),Value::from(tool));
 Ok(Value::Object(serde_json::Map::from_iter([("call_id".into(),Value::from(call_id)),("ok".into(),Value::Bool(true)),("output".into(),Value::String(output)),("content".into(),Value::Array(vec![])),("error".into(),Value::Null),("metadata".into(),Value::Object(metadata))])).to_string())
}
const MAX_JSON_OUTPUT_BYTES: usize = 1024 * 1024;
const OUTPUT_TRUNCATED: &str = "[Output truncated at 1 MiB. Narrow the query or search scope.]";

mod proteus_json_byte_count {// Exact byte accounting without retaining the rendered payload.

use std::io::{self, Write};

pub fn serialized_json_len(value: &impl serde_core::Serialize) -> serde_json::Result<usize> {
    let mut counter = ByteCounter::default();
    serde_json::to_writer(&mut counter, value)?;
    Ok(counter.into_count())
}

/// Exact byte count of a compact JSON string, including its two quotes.
pub fn serialized_json_str_len(text: &str) -> usize {
    let len = text.len();
    if !(32..=(isize::MAX as usize - 2) / 6).contains(&len) {
        // Short strings use the stock serializer. Very large ones preserve
        // its checked capacity behavior rather than overflowing arithmetic.
        return serialized_json_len(&text).expect("counting JSON string bytes");
    }

    // The compact writer preserves UTF-8 bytes except for these ASCII
    // escapes. Counting fixed blocks avoids a generic serializer traversal.
    fn extra(byte: u8) -> u8 {
        let escaped = (byte < 32) | (byte == b'"') | (byte == b'\\');
        let long_control = (byte < 8) | ((byte >= 14) & (byte < 32)) | (byte == 11);
        u8::from(escaped) + 4 * u8::from(long_control)
    }

    // A control escape contributes at most five extra bytes. Each subtotal
    // (32 * 5 at most) fits in a byte, allowing the compiler to vectorize it.
    let (blocks, tail) = text.as_bytes().as_chunks::<32>();
    let subtotal = |bytes: &[u8]| usize::from(bytes.iter().copied().map(extra).sum::<u8>());
    2 + len + blocks.iter().map(|block| subtotal(block)).sum::<usize>() + subtotal(tail)
}

#[cfg(test)]
#[test]
fn string_count_matches_compact_json_for_each_escape_and_block_boundary() {
    let every_ascii: String = (0..=127).map(char::from).collect();
    for prefix in 0..65 {
        for padding in [0, 1, 31, 32, 33, 67, 129] {
            let text = format!(
                "{}{every_ascii}日本語 пример 👩‍🚀 \u{2028}\u{2029} {padding}/{}",
                "x".repeat(prefix),
                "я".repeat(padding),
            );
            assert_eq!(
                serialized_json_str_len(&text),
                serde_json::to_vec(&text).unwrap().len()
            );
        }
    }
    for input in [
        "",
        "\"",
        "\\",
        "\0",
        " \r\n\t",
        "中文",
        "\u{7f}",
        "\u{10ffff}",
    ] {
        assert_eq!(
            serialized_json_str_len(input),
            serde_json::to_vec(input).unwrap().len()
        );
    }
}

#[derive(Default)]
pub struct ByteCounter(usize);

impl ByteCounter {
    pub fn into_count(self) -> usize {
        self.0
    }
}

impl Write for ByteCounter {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        // Match the representable capacity of the owned rendering.
        self.0 = self
            .0
            .checked_add(bytes.len())
            .filter(|length| *length <= isize::MAX as usize)
            .expect("capacity overflow");
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
#[test]
fn counter_accepts_all_bytes_and_preserves_capacity_overflow_as_panic() {
    let mut counter = ByteCounter(0);
    assert_eq!(counter.write("中😀".as_bytes()).unwrap(), 7);
    assert_eq!(counter.0, 7);
    assert_eq!(counter.write(b"").unwrap(), 0);
    assert!(counter.flush().is_ok());

    let mut counter = ByteCounter(isize::MAX as usize - 1);
    assert_eq!(counter.write(b"x").unwrap(), 1);
    assert_eq!(counter.0, isize::MAX as usize);
    assert_eq!(counter.write(b"").unwrap(), 0);
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| counter.write(b"x")));
    assert!(
        result.is_err(),
        "capacity overflow must not become an ignored error"
    );
    assert_eq!(counter.0, isize::MAX as usize);

    // Also exercise arithmetic overflow directly without allocating huge input.
    let mut counter = ByteCounter(usize::MAX);
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| counter.write(b"x")));
    assert!(result.is_err());
    assert_eq!(counter.0, usize::MAX);
}
}mod rg_capture {use std::{io::{self,BufRead},ops::ControlFlow};pub fn visit_bounded_lines_until(
    mut reader: impl BufRead,
    max_results: usize,
    retained_line_capacity: usize,
    mut accept: impl FnMut(&str) -> ControlFlow<(), bool>,
) -> io::Result<(usize, bool)> {
    let mut line = String::new();
    let mut accepted = 0;
    let mut batchable = true;
    'rows: while accepted < max_results {
        // Most rg rows fit the BufRead window. Give the visitor that
        // exact slice rather than copying it through a scratch String.
        let buffered = loop {
            match reader.fill_buf() {
                Ok([]) => return Ok((accepted, false)),
                Ok(bytes) => {
                    let Some(end) = memchr::memchr(b'\n', bytes) else {
                        break None;
                    };
                    if bytes.len() >= 512
                        && end < 128
                        && max_results - accepted >= 2 * BUFFERED_BATCH
                        && batchable
                    {
                        let prefix = &bytes[..bytes.len().min(1024)];
                        if let Some((used, added, stop)) =
                            visit_buffered_batch(prefix, end, &mut accept)
                        {
                            // Do not eat buffered rows after a visitor break or result cap.
                            reader.consume(used);
                            accepted += added;
                            if stop {
                                return Ok((accepted, true));
                            }
                            continue 'rows;
                        }
                        // Do not repeatedly probe long, split or invalid rows on
                        // the fallback path.
                        batchable = false;
                    }
                    let data = &bytes[..end];
                    let data = data.strip_suffix(b"\r").unwrap_or(data);
                    let visited = std::str::from_utf8(data).map(&mut accept).map_err(|_| {
                        io::Error::new(
                            io::ErrorKind::InvalidData,
                            "stream did not contain valid UTF-8",
                        )
                    });
                    break Some((end + 1, visited));
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                Err(error) => return Err(error),
            }
        };
        let decision = if let Some((bytes, visited)) = buffered {
            reader.consume(bytes);
            visited?
        } else {
            // Cross-buffer or unterminated lines keep the previous scratch
            // policy and BufRead's UTF-8 validation.
            if line.capacity() > retained_line_capacity {
                line = String::new();
            } else {
                line.clear();
            }
            if reader.read_line(&mut line)? == 0 {
                break;
            }
            let text = match line.strip_suffix('\n') {
                Some(text) => text.strip_suffix('\r').unwrap_or(text),
                None => line.as_str(),
            };
            let decision = accept(text);
            // Release oversized scratch even if subsequent complete lines
            // stay on the borrowed path.
            if line.capacity() > retained_line_capacity {
                line = String::new();
            }
            decision
        };
        match decision {
            ControlFlow::Continue(include) => accepted += usize::from(include),
            ControlFlow::Break(()) => return Ok((accepted, true)),
        }
    }
    Ok((accepted, false))
}

const BUFFERED_BATCH: usize = 8;

// Validate one complete, small group of rows in the current BufRead window.
// Retain the delimiter positions from that scan. If any part of the group is
// invalid, the ordinary per-line path still owns validation and error order.
#[cold]
#[inline(never)]
fn visit_buffered_batch(
    bytes: &[u8],
    first_end: usize,
    accept: &mut impl FnMut(&str) -> ControlFlow<(), bool>,
) -> Option<(usize, usize, bool)> {
    let begin = first_end + 1;
    let mut ends = [first_end; BUFFERED_BATCH];
    let mut delimiters = memchr::memchr_iter(b'\n', &bytes[begin..]);
    for end in &mut ends[1..] {
        *end = begin + delimiters.next()?;
    }
    let block = std::str::from_utf8(&bytes[..=ends[BUFFERED_BATCH - 1]]).ok()?;
    let mut start = 0;
    let mut accepted = 0;
    for end in ends {
        let text = &block[start..end];
        let text = text.strip_suffix('\r').unwrap_or(text);
        start = end + 1;
        match accept(text) {
            ControlFlow::Continue(include) => accepted += usize::from(include),
            ControlFlow::Break(()) => return Some((start, accepted, true)),
        }
    }
    Some((start, accepted, false))
}

}
type ProcessModuleResult<T>=Result<T,String>;
fn read_reply_shell(id:&str,name:&str,metadata:serde_json::Value)->Result<(serde_json::Value,usize),ProcessModuleError>{
 let mut metadata=match metadata{Value::Object(m)=>m,_=>serde_json::Map::new()};
 metadata.insert("tool".into(),Value::from(name));
 let envelope=Value::Object(serde_json::Map::from_iter([("call_id".into(),Value::from(id)),("ok".into(),Value::Bool(true)),("output".into(),Value::String(String::new())),("content".into(),Value::Array(vec![])),("error".into(),Value::Null),("metadata".into(),Value::Object(metadata))]));
 let shell=proteus_json_byte_count::serialized_json_len(&envelope).unwrap();
 Ok((envelope,shell))
}
pub(crate) fn encode_owned_ascii_result(
    id: &str,
    name: &str,
    output: String,
    metadata: serde_json::Value,
) -> ProcessModuleResult<String> {
    encode_owned_ascii_result_known_size(id, name, output, metadata, None)
}

fn encode_owned_ascii_result_known_size(
    id: &str,
    name: &str,
    output: String,
    metadata: serde_json::Value,
    encoded: Option<usize>,
) -> ProcessModuleResult<String> {
    debug_assert!(output.is_ascii());
    const SLOT: &str = "\"output\":\"\"";
    let shell = ok_result(id, name, String::new(), metadata.clone())?;
    let mut slots = shell.match_indices(SLOT);
    let (Some((key, _)), None) = (slots.next(), slots.next()) else {
        return ok_result(id, name, output, metadata);
    };
    let quote = key + SLOT.len() - 2;
    let raw = output.len();
    let encoded =
        encoded.unwrap_or_else(|| proteus_json_byte_count::serialized_json_str_len(&output));
    let total = shell.len() - 2 + encoded;
    if encoded == raw + 2 {
        let mut output = output;
        output.reserve_exact(total - raw);
        output.insert_str(0, &shell[..quote + 1]);
        output.push_str(&shell[quote + 1..]);
        output.shrink_to_fit();
        return Ok(output);
    }
    // The final body starts to the right of every unread source byte.
    // Work backward so a bounded, encoded chunk can replace its source
    // without overwriting the unread prefix.
    let mut bytes = output.into_bytes();
    bytes.reserve_exact(total - raw);
    bytes.resize(total, 0);
    let body_end = quote + encoded - 1;
    {
        let mut read = raw;
        let mut write = body_end;
        // Encode bounded ASCII chunks with the same stock serializer as
        // the SDK. Only this scratch allocation is separate from the reply.
        let mut scratch = Vec::with_capacity(6 * 4096 + 2);
        while read > 0 {
            let start = read.saturating_sub(4096);
            let chunk = std::str::from_utf8(&bytes[start..read]).expect("ASCII source chunk");
            scratch.clear();
            serde_json::to_writer(&mut scratch, chunk).expect("writing a JSON string to a Vec");
            let encoded = &scratch[1..scratch.len() - 1];
            write -= encoded.len();
            bytes[write..write + encoded.len()].copy_from_slice(encoded);
            read = start;
        }
        debug_assert_eq!(write, quote + 1);
    }
    bytes[quote] = b'"';
    bytes[body_end] = b'"';
    bytes[..quote].copy_from_slice(shell[..quote].as_bytes());
    bytes[body_end + 1..].copy_from_slice(shell[quote + 2..].as_bytes());
    bytes.shrink_to_fit();
    Ok(String::from_utf8(bytes).expect("validated source and JSON escapes"))
}

pub(crate) struct CollectedLines {
    output: String,
    pub(crate) count: usize,
    pub(crate) byte_limited: bool,
    encoded_bytes: Option<usize>,
}

impl CollectedLines {
    pub(crate) fn into_reply(
        self,
        id: &str,
        name: &str,
        metadata: serde_json::Value,
    ) -> ProcessModuleResult<String> {
        // The exact budget pass already counted this ASCII body, including
        // any whole-row rollback and footer. Reuse that witness rather than
        // growing another complete reply or counting its text again.
        if let Some(encoded) = self.encoded_bytes
            && self.output.is_ascii()
        {
            encode_owned_ascii_result_known_size(id, name, self.output, metadata, Some(encoded))
        } else {
            ok_result(id, name, self.output, metadata)
        }
    }
}

#[cfg(test)]
thread_local! {
    static JSON_BODY_BYTES_COUNTED: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn collect_lines(
    reader: impl BufRead,
    max_results: usize,
    render_line: fn(&str) -> &str,
) -> std::io::Result<CollectedLines> {
    use crate::proteus_json_byte_count::serialized_json_str_len;

    let footer = serialized_json_str_len(OUTPUT_TRUNCATED) - 2;
    // Quotes and the optional escaped newline + footer stay reserved.
    // Even if every UTF-8 byte escaped as `\u00xx`, this raw prefix would fit.
    let fast_raw_cap = (MAX_JSON_OUTPUT_BYTES - 4 - footer) / 6;
    let mut output = String::new();
    let mut encoded = 2; // output string quotes
    let mut exact = false;
    let mut rows = 0;
    let mut with_footer = (0, 0, None);
    let (count, byte_limited) = rg_capture::visit_bounded_lines_until(
        reader,
        max_results,
        MAX_JSON_OUTPUT_BYTES,
        |line| {
            let line = render_line(line);
            let separator = 2 * usize::from(rows != 0);
            if !exact {
                let raw_end = output
                    .len()
                    .saturating_add(usize::from(rows != 0))
                    .saturating_add(line.len());
                if raw_end <= fast_raw_cap {
                    append_collected_line(&mut output, line, rows != 0);
                    rows += 1;
                    with_footer = (rows, output.len(), None);
                    return ControlFlow::Continue(true);
                }
                // Count the admitted prefix, including its literal LF separators.
                #[cfg(test)]
                JSON_BODY_BYTES_COUNTED.with(|count| count.set(count.get() + output.len()));
                encoded = serialized_json_str_len(&output);
                // The previous fast prefix still fits with the footer.
                with_footer.2 = Some(encoded);
                exact = true;
            }
            // JSON escaping cannot shrink UTF-8. A row whose raw bytes
            // already exceed the remaining budget needs no encoding pass.
            if encoded + separator + line.len() > MAX_JSON_OUTPUT_BYTES {
                return ControlFlow::Break(());
            }
            #[cfg(test)]
            JSON_BODY_BYTES_COUNTED.with(|count| count.set(count.get() + line.len()));
            let body = serialized_json_str_len(line) - 2;
            let next = encoded + body + separator;
            if next > MAX_JSON_OUTPUT_BYTES {
                return ControlFlow::Break(());
            }
            append_collected_line(&mut output, line, rows != 0);
            rows += 1;
            encoded = next;
            if encoded + 2 + footer <= MAX_JSON_OUTPUT_BYTES {
                with_footer = (rows, output.len(), Some(encoded));
            }
            ControlFlow::Continue(true)
        },
    )?;
    if !byte_limited {
        return Ok(CollectedLines {
            output,
            count,
            byte_limited: false,
            encoded_bytes: exact.then_some(encoded),
        });
    }
    // Retain a whole-line prefix with space for the explanatory footer.
    output.truncate(with_footer.1);
    append_collected_line(&mut output, OUTPUT_TRUNCATED, with_footer.0 != 0);
    Ok(CollectedLines {
        output,
        count: with_footer.0,
        byte_limited: true,
        encoded_bytes: with_footer.2.map(|prefix| {
            prefix + 2 * usize::from(with_footer.0 != 0) + footer
        }),
    })
}
// The caller already admitted each complete row (or footer) against the
// encoded ceiling. Do not geometrically grow the raw buffer past that budget.
fn append_collected_line(output: &mut String, line: &str, separator: bool) {
    let needed = output.len() + usize::from(separator) + line.len();
    if needed > output.capacity() && output.capacity() > MAX_JSON_OUTPUT_BYTES / 2 {
        // Otherwise the ordinary growth rule still fits and keeps the small
        // and typical replies on precisely their existing allocation path.
        output.reserve_exact(MAX_JSON_OUTPUT_BYTES - output.len());
    }
    if separator {
        output.push('\n');
    }
    output.push_str(line);
}

#[cfg(test)]
mod tests {
    use std::io::{BufRead, BufReader, Cursor, ErrorKind};

    fn collect_lines(
        reader: impl BufRead,
        max_results: usize,
        render_line: fn(&str) -> &str,
    ) -> std::io::Result<(String, usize, bool)> {
        let result = super::collect_lines(reader, max_results, render_line)?;
        Ok((result.output, result.count, result.byte_limited))
    }

    #[test]
    fn capture_keeps_blank_lines_and_matches_lines_endings() {
        let input = "./one\r\n./Строка\n\r\r\n\n./tail\r";
        let reader = BufReader::with_capacity(3, Cursor::new(input));
        let (output, count, byte_limited) =
            collect_lines(reader, 8, |line| line.strip_prefix("./").unwrap_or(line)).unwrap();
        assert_eq!(output, "one\nСтрока\n\r\n\ntail\r");
        assert_eq!(count, 5);
        assert!(!byte_limited);
    }

    #[test]
    fn ordinary_results_need_no_escape_counting_pass() {
        use super::JSON_BODY_BYTES_COUNTED;

        let row = "dir/Строка-🦀-\"x\"-\t";
        let input = format!("{row}\r\n").repeat(4096);
        JSON_BODY_BYTES_COUNTED.with(|count| count.set(0));
        let (output, rows, capped) = collect_lines(Cursor::new(input), 4096, |line| line).unwrap();
        assert_eq!(rows, 4096);
        assert_eq!(output, format!("{row}\n").repeat(rows - 1) + row);
        assert!(!capped);
        assert_eq!(JSON_BODY_BYTES_COUNTED.with(|count| count.get()), 0);
    }

    #[test]
    fn deferred_counting_keeps_the_last_footer_safe_row() {
        use super::{MAX_JSON_OUTPUT_BYTES, OUTPUT_TRUNCATED};
        use crate::proteus_json_byte_count::serialized_json_str_len;

        let footer = serialized_json_str_len(OUTPUT_TRUNCATED) - 2;
        let first = "x".repeat((MAX_JSON_OUTPUT_BYTES - 4 - footer) / 6);
        let remaining = MAX_JSON_OUTPUT_BYTES - 4 - first.len();
        let second = "\0".repeat(remaining / 6) + &"x".repeat(remaining % 6);
        let two_rows = format!("{first}\n{second}");
        let (output, rows, capped) =
            collect_lines(Cursor::new(format!("{two_rows}\n")), 3, |line| line).unwrap();
        assert_eq!((output, rows, capped), (two_rows.clone(), 2, false));
        let (output, rows, capped) =
            collect_lines(Cursor::new(format!("{two_rows}\nx\n")), 3, |line| line).unwrap();
        assert_eq!(
            (output, rows, capped),
            (format!("{first}\n{OUTPUT_TRUNCATED}"), 1, true)
        );
    }

    #[test]
    fn exact_wire_cap_preserves_the_whole_last_row_when_no_overflow() {
        use super::{MAX_JSON_OUTPUT_BYTES, OUTPUT_TRUNCATED};

        let full = "x".repeat(MAX_JSON_OUTPUT_BYTES - 2);
        let (output, rows, capped) =
            collect_lines(Cursor::new(format!("{full}\n")), 9, |line| line).unwrap();
        assert_eq!((output, rows, capped), (full.clone(), 1, false));

        let (output, rows, capped) =
            collect_lines(Cursor::new(format!("{full}\nx\n")), 9, |line| line).unwrap();
        assert_eq!((output.as_str(), rows, capped), (OUTPUT_TRUNCATED, 0, true));
    }

    #[test]
    fn long_result_never_retains_growth_slack_beyond_the_byte_budget() {
        use super::{MAX_JSON_OUTPUT_BYTES, OUTPUT_TRUNCATED};

        // Ripgrep's permitted 2,000-column rows need not make its buffer
        // grow at powers of two. This fixture nears the budget with many rows.
        let row = "x".repeat(1901);
        let input = format!("{row}\n").repeat(660);
        let (output, count, capped) =
            collect_lines(Cursor::new(input.as_bytes()), 660, |line| line).unwrap();
        assert!(capped);
        assert_eq!(output, format!("{row}\n").repeat(count) + OUTPUT_TRUNCATED);
        assert!(count > 500);
        assert!(output.capacity() <= MAX_JSON_OUTPUT_BYTES);
        assert!(serde_json::to_vec(&output).unwrap().len() <= MAX_JSON_OUTPUT_BYTES);
    }

    #[test]
    fn later_overlong_row_can_be_rejected_before_counting_json_escapes() {
        use super::{JSON_BODY_BYTES_COUNTED, OUTPUT_TRUNCATED};

        let first = "abc🙂".repeat(86_000);
        let second = "з".repeat(305_000);
        let input = format!("{first}\n{second}\n");
        JSON_BODY_BYTES_COUNTED.with(|count| count.set(0));
        let (output, count, capped) = collect_lines(Cursor::new(input), 9, |line| line).unwrap();
        assert_eq!((count, capped), (1, true));
        assert!(output == format!("{first}\n{OUTPUT_TRUNCATED}"));
        let visited = JSON_BODY_BYTES_COUNTED.with(std::cell::Cell::get);
        println!("bytes offered to exact JSON escape counter: {visited}");
        assert_eq!(visited, first.len());
    }

    #[test]
    fn normalized_rows_still_count_real_json_expansion() {
        use super::{MAX_JSON_OUTPUT_BYTES, OUTPUT_TRUNCATED};

        let first = "a".repeat(MAX_JSON_OUTPUT_BYTES / 2);
        // It would fit counting decoded UTF-8 alone; it does not fit after
        // accounting for the JSON escapes and existing output.
        let second = "\u{0001}".repeat(MAX_JSON_OUTPUT_BYTES / 8);
        let input = format!("{first}\n./{second}\n");
        let (output, count, capped) = collect_lines(Cursor::new(input), 9, |line| {
            line.strip_prefix("./").unwrap_or(line)
        })
        .unwrap();
        assert_eq!((count, capped), (1, true));
        assert!(output == format!("{first}\n{OUTPUT_TRUNCATED}"));
    }

    #[test]
    fn counted_ascii_reply_reuses_exact_body_size_through_footer_rollback() {
        use super::{MAX_JSON_OUTPUT_BYTES, OUTPUT_TRUNCATED};
        use serde_json::json;

        let first = "x".repeat((MAX_JSON_OUTPUT_BYTES - 4 - OUTPUT_TRUNCATED.len()) / 6);
        let remaining = MAX_JSON_OUTPUT_BYTES - 4 - first.len();
        let second = "\0".repeat(remaining / 6) + &"x".repeat(remaining % 6);
        for text in [
            format!("{first}\n{second}\n"),
            format!("{first}\n{second}\nx\n"),
            format!("{}\n", "a line with ordinary ASCII text".repeat(30_000)),
            format!("{}\n", "🦀".repeat(60_000)),
        ] {
            let result = super::collect_lines(Cursor::new(text), 10, |line| line).unwrap();
            if let Some(encoded) = result.encoded_bytes {
                assert_eq!(encoded, serde_json::to_string(&result.output).unwrap().len());
            }
            let metadata = json!({"path": "🦀/file", "pattern": "\"output\":\"\""});
            let expected =
                super::ok_result("id", "grep", result.output.clone(), metadata.clone()).unwrap();
            let actual = result.into_reply("id", "grep", metadata).unwrap();
            assert_eq!(actual, expected);
        }
    }

    #[test]
    fn capture_stops_at_cap_without_decoding_later_lines() {
        let input = &b"a\n\n\xff\n"[..];
        assert_eq!(
            collect_lines(Cursor::new(input), 2, |line| line).unwrap(),
            ("a\n".to_owned(), 2, false)
        );
        assert_eq!(
            collect_lines(Cursor::new(input), 3, |line| line)
                .unwrap_err()
                .kind(),
            ErrorKind::InvalidData
        );
    }
}

#[cfg(test)]
#[test]
fn owned_ascii_result_matches_compact_sdk_reply_and_capacity() {
    use serde_json::json;
    let ascii: String = (0..=127).map(char::from).collect();
    for text in [
        "unescaped".repeat(40_000),
        ascii.repeat(4096),
        format!(
            "{}{}{}",
            "literal".repeat(4096),
            "\t\n\"\\".repeat(65536),
            "tail"
        ),
    ] {
        let metadata = json!({"path":"file \"output\":\"\"", "total_lines":5});
        let expected = ok_result(
            "escaped \"output\":\"\"",
            "read_file",
            text.clone(),
            metadata.clone(),
        )
        .unwrap();
        let actual =
            encode_owned_ascii_result("escaped \"output\":\"\"", "read_file", text, metadata)
                .unwrap();
        assert_eq!(actual, expected);
        assert_eq!(actual.capacity(), actual.len());
    }
    for prefix in 4088..4105 {
        for suffix in 4093..4101 {
            let text = format!("{}{ascii}{}", "x".repeat(prefix), "y".repeat(suffix));
            let expected = ok_result("id", "read_file", text.clone(), json!({})).unwrap();
            let actual = encode_owned_ascii_result("id", "read_file", text, json!({})).unwrap();
            assert_eq!(actual, expected);
        }
    }
}
fn collect_lines_old(
    reader: impl BufRead,
    max_results: usize,
    render_line: fn(&str) -> &str,
) -> std::io::Result<(String, usize, bool)> {
    use proteus_json_byte_count::serialized_json_str_len;

    let footer = serialized_json_str_len(OUTPUT_TRUNCATED) - 2;
    // Quotes and the optional escaped newline + footer stay reserved.
    // Even if every UTF-8 byte escaped as `\u00xx`, this raw prefix would fit.
    let fast_raw_cap = (MAX_JSON_OUTPUT_BYTES - 4 - footer) / 6;
    let mut output = String::new();
    let mut encoded = 2; // output string quotes
    let mut exact = false;
    let mut rows = 0;
    let mut with_footer = (0, 0);
    let (count, byte_limited) = rg_capture::visit_bounded_lines_until(
        reader,
        max_results,
        MAX_JSON_OUTPUT_BYTES,
        |line| {
            let line = render_line(line);
            let separator = 2 * usize::from(rows != 0);
            if !exact {
                let raw_end = output
                    .len()
                    .saturating_add(usize::from(rows != 0))
                    .saturating_add(line.len());
                if raw_end <= fast_raw_cap {
                    append_collected_line(&mut output, line, rows != 0);
                    rows += 1;
                    with_footer = (rows, output.len());
                    return ControlFlow::Continue(true);
                }
                // Count the admitted prefix, including its literal LF separators.
                #[cfg(test)]
                JSON_BODY_BYTES_COUNTED.with(|count| count.set(count.get() + output.len()));
                encoded = serialized_json_str_len(&output);
                exact = true;
            }
            // JSON escaping cannot shrink UTF-8. A row whose raw bytes
            // already exceed the remaining budget needs no encoding pass.
            if encoded + separator + line.len() > MAX_JSON_OUTPUT_BYTES {
                return ControlFlow::Break(());
            }
            #[cfg(test)]
            JSON_BODY_BYTES_COUNTED.with(|count| count.set(count.get() + line.len()));
            let body = serialized_json_str_len(line) - 2;
            let next = encoded + body + separator;
            if next > MAX_JSON_OUTPUT_BYTES {
                return ControlFlow::Break(());
            }
            append_collected_line(&mut output, line, rows != 0);
            rows += 1;
            encoded = next;
            if encoded + 2 + footer <= MAX_JSON_OUTPUT_BYTES {
                with_footer = (rows, output.len());
            }
            ControlFlow::Continue(true)
        },
    )?;
    if !byte_limited {
        return Ok((output, count, false));
    }
    // Retain a whole-line prefix with space for the explanatory footer.
    output.truncate(with_footer.1);
    append_collected_line(&mut output, OUTPUT_TRUNCATED, with_footer.0 != 0);
    Ok((output, with_footer.0, true))
}
use std::{fs,io::Cursor,hint::black_box,time::Instant};
fn ticks()->u64{
 let s=fs::read_to_string("/proc/self/stat").unwrap();
 let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();
 p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let m=&args[1];let n:usize=args[2].parse().unwrap();
 let s=match m.as_str(){
 "realordinary"=>fs::read_to_string("/tmp/modules-grep-sized/fixtures/ordinary.capture").unwrap(),
 "realescaped"=>fs::read_to_string("/tmp/modules-grep-sized/fixtures/escaped.capture").unwrap(),
 "realunicode"=>fs::read_to_string("/tmp/modules-grep-sized/fixtures/unicode.capture").unwrap(),
 "mixed"=>"./файл.rs:123:let value = \"résumé\"; 🦀\n".repeat(20000),
 "small"=>"./path:1:ordinary source\n".repeat(50),
 _=>panic!()
 };
 let meta=serde_json::json!({"pattern":"target","path":"a/🦀","match_count":50,"truncated":true});
 let old=||{let (mut o,c,l)=collect_lines_old(Cursor::new(s.as_bytes()),99999,|x|x).unwrap();black_box((c,l));if c==0&&!l{o.push_str("(no matches)")}else{o.shrink_to_fit();}ok_result("id","grep",o,meta.clone()).unwrap()};
 let new=||{let mut r=collect_lines(Cursor::new(s.as_bytes()),99999,|x|x).unwrap();black_box((r.count,r.byte_limited));if r.count==0&&!r.byte_limited{r.output.push_str("(no matches)");r.encoded_bytes=None;}else{r.output.shrink_to_fit();}r.into_reply("id","grep",meta.clone()).unwrap()};
 assert_eq!(old(),new());
 for _ in 0..3{black_box(old());black_box(new());}
 let orders=[[0,1,2],[2,0,1],[1,2,0],[2,1,0],[0,2,1],[1,0,2],[2,0,1]];
 let mut all=[Vec::new(),Vec::new(),Vec::new()];
 for (i,order) in orders.into_iter().enumerate(){
 let mut v=[0.0;3];for a in order{let before=ticks();let t=Instant::now();for _ in 0..n{black_box(if a==2{new()}else{old()});}let elapsed=ticks()-before;v[a]=elapsed as f64*10000./n as f64;black_box(t.elapsed());all[a].push(v[a]);}
 println!("{m} {i} {:?}",v);
 }
 for a in 0..3{all[a].sort_by(f64::total_cmp)}
 println!("{m} median {:?}", [all[0][3],all[1][3],all[2][3]]);
}
