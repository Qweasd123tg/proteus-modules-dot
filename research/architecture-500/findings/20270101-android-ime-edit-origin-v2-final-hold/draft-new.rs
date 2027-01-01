//! GPUI lays out UTF-8 bytes. Android's InputConnection edits UTF-16 ranges.
use std::ops::Range;

#[derive(Default)]
pub struct Draft {
    pub text: String,
    // Always sorted byte offsets. Only the direction decides which end moves.
    pub selection: Range<usize>,
    pub(crate) reversed: bool,
    #[cfg(target_os = "android")]
    pub(crate) ime_token: std::cell::Cell<u64>,
    pub marked: Option<Range<usize>>,
    text_revision: u64,
}

// Inspect long ASCII runs in batches inside is_ascii. Locate the byte
// within the first mixed full block without revisiting every byte.
fn ascii_prefix(bytes: &[u8]) -> usize {
    if bytes.len() >= 4 * 1024 {
        return ascii_prefix_bulk(bytes);
    }
    ascii_prefix_blocks(bytes)
}

#[inline(never)]
fn ascii_prefix_bulk(bytes: &[u8]) -> usize {
    const LARGE: usize = 1024;
    let (blocks, tail) = bytes.as_chunks::<LARGE>();
    if let Some(block) = blocks.iter().position(|block| !block.is_ascii()) {
        return block * LARGE + ascii_prefix_blocks(&blocks[block]);
    }
    blocks.len() * LARGE + ascii_prefix_blocks(tail)
}

fn ascii_prefix_blocks(bytes: &[u8]) -> usize {
    const BLOCK: usize = 256;
    for (block, chunk) in bytes.chunks(BLOCK).enumerate() {
        if !chunk.is_ascii() {
            let prefix = if let Some(full) = chunk.first_chunk::<BLOCK>() {
                first_non_ascii_word(full)
            } else {
                chunk.iter().position(|byte| !byte.is_ascii()).unwrap()
            };
            return block * BLOCK + prefix;
        }
    }
    bytes.len()
}

#[inline(never)]
fn first_non_ascii_word(block: &[u8; 256]) -> usize {
    const HIGH: u64 = 0x8080_8080_8080_8080;
    let (words, _) = block.as_chunks::<8>();
    for (i, word) in words.iter().enumerate() {
        // Little-endian assigns the least significant set bit to the
        // first non-ASCII byte, regardless of the machine's byte order.
        let high = u64::from_le_bytes(*word) & HIGH;
        if high != 0 {
            return i * 8 + high.trailing_zeros() as usize / 8;
        }
    }
    block.len()
}

fn utf16_len(text: &str) -> usize {
    if text.len() < 64 {
        return text.encode_utf16().count();
    }
    let bytes = text.as_bytes();
    if bytes.len() >= 256 {
        return utf16_len_batches(bytes);
    }
    utf16_len_words(bytes)
}

#[inline(never)]
fn utf16_len_words(bytes: &[u8]) -> usize {
    // A valid UTF-8 slice contributes one UTF-16 unit per leading byte
    // (including ASCII), plus one per four-byte scalar. A scalar may
    // straddle two words: only its leading byte changes these counts.
    const HIGH: u64 = 0x8080_8080_8080_8080;
    let (words, tail) = bytes.as_chunks::<8>();
    let whole = words.iter().fold(0, |units, word| {
        let w = u64::from_ne_bytes(*word);
        let pairs = w & (w << 1);
        // The high bit marks a leader (anything but 10......).
        // A four-byte leader has two adjacent pairs of ones, 1111....
        // Mark its extra unit in the next bit down so the two sets can
        // use one population count without overlapping.
        let leads = (!w | pairs) & HIGH;
        let extra = ((pairs >> 1) & (pairs << 1)) & (HIGH >> 1);
        units + (leads | extra).count_ones() as usize
    });
    whole + tail.iter().map(|&b| {
        usize::from(b & 0xc0 != 0x80) + usize::from(b >= 0xf0)
    }).sum::<usize>()
}

// Reporting the current byte selection to InputConnection need not count
// every UTF-8 leader again after a short non-ASCII header in a large paste.
// Small reports and UTF-16-to-byte edit conversion keep their old paths.
fn utf16_report_len(text: &str) -> usize {
    if text.len() >= 8 * 1024 {
        return utf16_report_long_len(text);
    }
    utf16_len(text)
}

#[inline(never)]
fn utf16_report_long_len(mut text: &str) -> usize {
    const BLOCK: usize = 2 * 1024;
    let mut units = 0;
    while text.len() >= BLOCK {
        let (block, remaining) = text.split_at(text.floor_char_boundary(BLOCK));
        units += if block.is_ascii() {
            block.len()
        } else {
            utf16_len_batches(block.as_bytes())
        };
        text = remaining;
    }
    units + utf16_len(text)
}

#[inline(never)]
fn utf16_len_batches(bytes: &[u8]) -> usize {
    const HIGH: u64 = 0x8080_8080_8080_8080;
    const BYTE_SUM: u64 = 0x0101_0101_0101_0101;
    let (chunks, tail) = bytes.as_chunks::<64>();
    let mut units = 0;
    for chunk in chunks {
        let (words, _) = chunk.as_chunks::<8>();
        let mut lanes = 0;
        for word in words {
            let w = u64::from_ne_bytes(*word);
            let pairs = w & (w << 1);
            let leads = ((!w | pairs) & HIGH) >> 7;
            let extra = (((pairs >> 1) & (pairs << 1)) & (HIGH >> 1)) >> 6;
            lanes += leads + extra;
        }
        // At most eight words contribute 0, 1 or 2 per byte lane.
        // Neither a lane nor the horizontal 64-byte sum can carry.
        units += (lanes.wrapping_mul(BYTE_SUM) >> 56) as usize;
    }
    // Byte chunks may split a scalar. Both counters count only its lead.
    units + utf16_len_words(tail)
}

const SKIP_UTF8_BYTES: usize = 512;
// The initial skip needs enough distance to amortize entering the block
// counter; a smaller remainder can still be skipped once there.
const MIN_SKIP_UTF8_UNITS: usize = 256;

#[inline(never)]
fn skip_utf8_blocks(
    text: &str, mut byte: usize, mut units: usize, target: usize,
) -> (usize, usize) {
    // UTF-16 length never exceeds UTF-8 byte length. A bounded block whose
    // entire byte length fits before the requested position cannot cross
    // it (including a position inside a surrogate pair).
    while target.saturating_sub(units) >= SKIP_UTF8_BYTES && byte < text.len() {
        let end = text.floor_char_boundary((byte + SKIP_UTF8_BYTES).min(text.len()));
        let block = &text[byte..end];
        // A mixed draft often has long ASCII runs after the first Unicode
        // scalar. A proven full ASCII block has one UTF-16 unit per byte.
        units += if block.len() == SKIP_UTF8_BYTES && block.is_ascii() {
            SKIP_UTF8_BYTES
        } else {
            utf16_len(block)
        };
        byte = end;
    }
    // A far caret can still leave hundreds of units for the scalar walk.
    // Below the full block size, the remaining unit count itself bounds a
    // smaller byte block. Keep the scalar walk for actual rounding.
    const TAIL_BYTES: usize = 96;
    while text.len() - byte >= TAIL_BYTES {
        let remaining = target.saturating_sub(units);
        if remaining < TAIL_BYTES {
            break;
        }
        let end = text.floor_char_boundary(byte.saturating_add(remaining).min(text.len()));
        units += utf16_len(&text[byte..end]);
        byte = end;
    }
    (byte, units)
}

#[inline]
fn from_utf16_ranges(
    text: &str,
    units: Range<usize>,
    editing: bool,
) -> (Range<usize>, Range<usize>) {
    // Before the first non-ASCII byte, UTF-16 units and UTF-8 offsets
    // agree. Only inspect the requested prefix, even in a mixed draft.
    let end = units.end.max(units.start).min(text.len());
    let prefix = if end >= 256 {
        let prefix = ascii_prefix(&text.as_bytes()[..end]);
        if prefix == end {
            let range = units.start.min(end)..end;
            return (range.clone(), range);
        }
        prefix
    } else {
        0
    };
    // Java can ask to replace just one UTF-16 code unit of a surrogate
    // pair. Rust strings cannot contain the other half on its own. Cover
    // the full scalar only for a nonempty mutation; leave caret and query
    // rounding unchanged when Android only inspects a range.
    let cover_start = editing && units.start < units.end;
    let stop = units.end.max(units.start);
    // A near caret uses the existing single scalar walk. A wide selection
    // (e.g. Android's get-text, select-all or replace) only needs scalar
    // rounding near its endpoints; its middle has no visible boundary.
    const WIDE: usize = 4 * SKIP_UTF8_BYTES;
    if stop - units.start >= WIDE && text.len() - prefix >= WIDE {
        return wide_utf16_range(text, prefix, units.start..stop, cover_start);
    }
    let (scan_start, mut offset) = if units.start.saturating_sub(prefix) >= MIN_SKIP_UTF8_UNITS {
        skip_utf8_blocks(text, prefix, prefix, units.start)
    } else {
        (prefix, prefix)
    };
    let mut start = (units.start < prefix).then_some((units.start, units.start));
    for (relative, ch) in text[scan_start..].char_indices() {
        let byte = scan_start + relative;
        let next = offset + ch.len_utf16();
        if start.is_none() && (offset >= units.start || (cover_start && next > units.start)) {
            start = Some((byte, offset));
        }
        if offset >= stop {
            let (byte_start, unit_start) = start.unwrap_or((byte, offset));
            return (byte_start..byte, unit_start..offset);
        }
        offset = next;
    }
    let (byte_start, unit_start) = start.unwrap_or((text.len(), offset));
    (byte_start..text.len(), unit_start..offset)
}

fn scalar_utf16_position(
    text: &str, byte: usize, mut units: usize, target: usize, cover: bool,
) -> (usize, usize) {
    for (relative, ch) in text[byte..].char_indices() {
        let next = units + ch.len_utf16();
        if units >= target || (cover && next > target) {
            return (byte + relative, units);
        }
        units = next;
    }
    (text.len(), units)
}

#[cold]
#[inline(never)]
fn wide_utf16_range(
    text: &str, prefix: usize, target: Range<usize>, cover_start: bool,
) -> (Range<usize>, Range<usize>) {
    let start = (target.start < prefix).then_some(target.start);
    let (byte, offset) = if target.start.saturating_sub(prefix) >= MIN_SKIP_UTF8_UNITS {
        skip_utf8_blocks(text, prefix, prefix, target.start)
    } else {
        (prefix, prefix)
    };
    let (byte, units) = if start.is_some() {
        (byte, offset)
    } else {
        scalar_utf16_position(text, byte, offset, target.start, cover_start)
    };
    let start_byte = start.unwrap_or(byte);
    let start_units = start.unwrap_or(units);
    // Preserve the first endpoint before skipping blocks towards the
    // second. Resume with the UTF-16 count at this actual scalar boundary,
    // not at the requested offset (which can split a surrogate pair).
    let (byte, units) = skip_utf8_blocks(text, byte, units, target.end);
    let (end, end_units) = scalar_utf16_position(text, byte, units, target.end, false);
    (start_byte..end, start_units..end_units)
}

fn from_utf16(text: &str, units: Range<usize>, editing: bool) -> Range<usize> {
    // A full byte-only selection need not rescan a pasted draft: its
    // UTF-16 length cannot exceed its UTF-8 byte length. Keep nonzero
    // starts and reported UTF-16 coordinates on the original path.
    if units.start == 0 && units.end >= text.len() {
        return 0..text.len();
    }
    if text.len() >= 8 * 1024 && units.end >= text.len() {
        return utf16_tail_bytes(text, units.start, editing);
    }
    from_utf16_ranges(text, units, editing).0
}

#[cold]
#[inline(never)]
fn utf16_tail_bytes(text: &str, start: usize, editing: bool) -> Range<usize> {
    let end = text.len();
    // The requested end is at or past this UTF-8 length, which bounds
    // the complete UTF-16 length. A byte-only range need not count the
    // remaining UTF-16 units, including on a stale selection past EOF.
    if start >= end {
        return end..end;
    }
    // An edit covers the full first scalar; keep a nonempty request
    // for that rounding rule even though we only need its start.
    let through = start + usize::from(editing);
    let (prefix, _) = from_utf16_ranges(text, start..through, editing);
    prefix.start..end
}

// Two printable ASCII scalars always have a grapheme break between
// them. CR/LF, controls and any Unicode edge keep Unicode segmentation.
fn plain_grapheme_byte(byte: u8) -> bool {
    (b' '..=b'~').contains(&byte)
}

const LARGE_REPLACEMENT: usize = 16 * 1024;
const PASTE_PREFIX_BYTES: usize = 4 * 1024;

#[cold]
#[inline(never)]
fn overwrite_large_draft(text: &mut String, replacing: &Range<usize>, new: &str) -> bool {
    if replacing.end != text.len() {
        return overwrite_near_complete_draft(text, replacing, new);
    }
    if replacing.start != 0 {
        // Splice need not stage an iterator when there is no suffix to move.
        text.truncate(replacing.start);
        text.push_str(new);
        return true;
    }
    let old = text.capacity();
    if new.len() <= old {
        text.clear();
    } else {
        let Some(capacity) = old.checked_mul(2).filter(|&n| n <= isize::MAX as usize) else {
            return false;
        };
        if old < LARGE_REPLACEMENT || new.len() - old > old / 2 {
            return false;
        }
        // Keep the same geometric reserve as replace_range for later
        // typing, but don't move the old buffer before overwriting it.
        *text = String::new();
        text.reserve_exact(capacity);
    }
    text.push_str(new);
    true
}

// Large replacements with only a short surviving prefix/suffix can copy
// those edges once instead of driving a byte-by-byte splice. Stack use is
// bounded and ordinary edits still go through the regular replacement.
#[cold]
#[inline(never)]
fn overwrite_near_complete_draft(text: &mut String, replacing: &Range<usize>, new: &str) -> bool {
    const EDGE_BYTES: usize = 4 * 1024;
    let prefix = replacing.start;
    let suffix = &text[replacing.end..];
    let keep = prefix + suffix.len();
    if keep > EDGE_BYTES || replacing.len() < LARGE_REPLACEMENT {
        return false;
    }
    let old = text.capacity();
    let Some(required) = keep.checked_add(new.len()) else { return false };
    let growth = if required > old {
        // Preserve the regular geometric capacity and don't discard the
        // old allocation for an exceptional growth request.
        let Some(cap) = old.checked_mul(2).filter(|&n| n <= isize::MAX as usize) else {
            return false;
        };
        if old < LARGE_REPLACEMENT || required - old > old / 2 {
            return false;
        }
        cap
    } else {
        0
    };

    let mut saved = [0; EDGE_BYTES];
    // These are complete UTF-8 slices; their concatenation stays UTF-8.
    // Only retain the prefix if growing retires its original backing.
    let saved_prefix = if growth == 0 { 0 } else { prefix };
    saved[..saved_prefix].copy_from_slice(&text.as_bytes()[..saved_prefix]);
    let saved_end = saved_prefix + suffix.len();
    saved[saved_prefix..saved_end].copy_from_slice(suffix.as_bytes());
    let saved = std::str::from_utf8(&saved[..saved_end]).expect("copied valid draft edges");

    if growth == 0 {
        text.truncate(prefix);
    } else {
        *text = String::new();
        text.reserve_exact(growth);
        text.push_str(&saved[..saved_prefix]);
    }
    text.push_str(new);
    text.push_str(&saved[saved_prefix..]);
    true
}

fn selection_bytes(text: &str, anchor: usize, head: usize) -> Range<usize> {
    // Outward rounding for non-empty selections, forward for a caret.
    from_utf16(text, anchor.min(head)..anchor.max(head), true)
}

// Android sends the selection and composing region in one transaction.
// On a long draft those nearby ranges share the same expensive prefix.
// Prove a small encompassing UTF-8 slice once, then round both boundaries
// inside it with the existing edit/caret rules.
#[inline(never)]
fn nearby_composing_ranges(
    text: &str, anchor: usize, head: usize, mark_start: usize, mark_end: usize,
) -> Option<(Range<usize>, Range<usize>)> {
    const SHARED_PREFIX_UNITS: usize = 8 * 1024;
    const MAX_LOCAL_UNITS: usize = 1024;
    let start = anchor.min(head).min(mark_start).min(mark_end);
    let end = anchor.max(head).max(mark_start).max(mark_end);
    if start < SHARED_PREFIX_UNITS || end - start > MAX_LOCAL_UNITS {
        return None;
    }
    let (bytes, units) = from_utf16_ranges(text, start..end, true);
    let slice = &text[bytes.clone()];
    let local = |a: usize, b: usize| {
        let range = selection_bytes(slice, a.saturating_sub(units.start), b.saturating_sub(units.start));
        bytes.start + range.start..bytes.start + range.end
    };
    Some((local(anchor, head), local(mark_start, mark_end)))
}

// The old mutation conversion already proves a byte/UTF-16 origin in the
// unchanged prefix. Reuse it only for a nearby post-edit range. The existing
// tail-byte shortcut in from_utf16 is deliberately excluded by the caller.
#[inline]
fn proxy_endpoints_after(
    origin: usize, anchor: usize, head: usize, mark: Option<(usize, usize)>,
) -> bool {
    const MAX_LOCAL_UNITS: usize = 1024;
    let mut first = anchor.min(head);
    let mut last = anchor.max(head);
    if let Some((start, end)) = mark {
        first = first.min(start).min(end);
        last = last.max(start).max(end);
    }
    first >= origin && last - origin <= MAX_LOCAL_UNITS
}

#[inline]
fn proxy_edit_origin_eligible(
    text: &str, replace: &Range<usize>, anchor: usize, head: usize,
    mark: Option<(usize, usize)>,
) -> bool {
    const SHARED_PREFIX_UNITS: usize = 8 * 1024;
    replace.start >= SHARED_PREFIX_UNITS
        && replace.end < text.len()
        && proxy_endpoints_after(replace.start, anchor, head, mark)
}

fn proxy_ranges_from_origin(
    text: &str, byte: usize, units: usize, anchor: usize, head: usize,
    mark: Option<(usize, usize)>,
) -> Option<(Range<usize>, Option<Range<usize>>)> {
    // Outward edit rounding can move the old origin backwards; a caret
    // inside a surrogate pair can move it forwards. Recheck actual units.
    if !proxy_endpoints_after(units, anchor, head, mark) {
        return None;
    }
    let suffix = &text[byte..];
    let local = |a: usize, b: usize| {
        let range = selection_bytes(suffix, a - units, b - units);
        byte + range.start..byte + range.end
    };
    Some((local(anchor, head), mark.map(|(a, b)| local(a, b)).filter(|r| !r.is_empty())))
}

impl Draft {
    pub(crate) fn select_utf16(&mut self, anchor: usize, head: usize) {
        self.selection = selection_bytes(&self.text, anchor, head);
        self.reversed = anchor > head && !self.selection.is_empty();
    }

    pub(crate) fn head(&self) -> usize {
        if self.reversed { self.selection.start } else { self.selection.end }
    }

    // One complete EditText transaction. Only the first seven separators are
    // protocol; arbitrary user text (including colons and NUL) follows.
    pub(crate) fn apply_proxy_edit(&mut self, token: u64, event: &str) -> bool {
        if self.text.len() >= 8 * 1024 {
            self.proxy_transaction::<true>(token, event)
        } else {
            self.proxy_transaction::<false>(token, event)
        }
    }

    #[inline(never)]
    fn proxy_transaction<const PAIR: bool>(&mut self, token: u64, event: &str) -> bool {
        let mut parts = event.splitn(8, ':');
        let mut number = || parts.next()?.parse::<u64>().ok();
        let (Some(id), Some(anchor), Some(head), Some(start), Some(end), Some(a), Some(b)) =
            (number(), number(), number(), number(), number(), number(), number()) else { return false };
        let Some(text) = parts.next() else { return false };
        if token == 0 || id != token || a > b || b > self.text.len() as u64 {
            return false;
        }
        if a != b || !text.is_empty() {
            let replace = a as usize..b as usize;
            if PAIR {
                let (anchor, head) = (anchor as usize, head as usize);
                let mark = (start < end).then_some((start as usize, end as usize));
                if proxy_edit_origin_eligible(&self.text, &replace, anchor, head, mark) {
                    if self.edit_proxy_from_origin(replace, text, anchor, head, mark) {
                        return true;
                    }
                    // The replacement already happened. Only the range
                    // projection below still needs its conservative fallback.
                } else {
                    self.edit(Some(replace), text, false, None);
                }
            } else {
                self.edit(Some(replace), text, false, None);
            }
        }
        if PAIR && start < end && self.text.len() >= 8 * 1024
            && self.apply_nearby_composing_ranges(
                anchor as usize, head as usize, start as usize, end as usize,
            )
        {
            return true;
        }
        self.select_utf16(anchor as usize, head as usize);
        self.marked = (start < end).then(|| selection_bytes(&self.text, start as usize, end as usize))
            .filter(|r| !r.is_empty());
        true
    }

    #[cold]
    #[inline(never)]
    fn apply_nearby_composing_ranges(
        &mut self, anchor: usize, head: usize, start: usize, end: usize,
    ) -> bool {
        let Some((selection, marked)) = nearby_composing_ranges(&self.text, anchor, head, start, end) else {
            return false;
        };
        self.reversed = anchor > head && !selection.is_empty();
        self.selection = selection;
        self.marked = (!marked.is_empty()).then_some(marked);
        true
    }

    /// Apply an admitted Java replacement exactly once. Only the old
    /// unchanged prefix survives as an origin; retain neither a cache nor
    /// any state between transactions. False means post-edit range fallback.
    #[cold]
    #[inline(never)]
    fn edit_proxy_from_origin(
        &mut self, replace: Range<usize>, new: &str, anchor: usize, head: usize,
        mark: Option<(usize, usize)>,
    ) -> bool {
        let (bytes, units) = from_utf16_ranges(&self.text, replace, true);
        let (byte, unit) = (bytes.start, units.start);
        // edit(Some(..)) eagerly retires the previous marked range.
        let _ = self.marked.take();
        self.edit_resolved(bytes, new, false, None);
        let Some((selection, marked)) =
            proxy_ranges_from_origin(&self.text, byte, unit, anchor, head, mark)
        else {
            return false;
        };
        self.reversed = anchor > head && !selection.is_empty();
        self.selection = selection;
        self.marked = marked;
        true
    }

    pub fn text_revision(&self) -> u64 {
        self.text_revision
    }

    pub fn bytes(&self, range: Range<usize>) -> Range<usize> {
        from_utf16(&self.text, range, false)
    }
    /// Get an IME query's borrowed UTF-8 text and the UTF-16 range after
    /// rounding/clamping. Both offsets are already known during the walk.
    pub(crate) fn text_for_utf16(&self, range: Range<usize>) -> (&str, Range<usize>) {
        let (bytes, actual) = from_utf16_ranges(&self.text, range, false);
        (&self.text[bytes], actual)
    }

    pub fn utf16(&self, range: Range<usize>) -> Range<usize> {
        // Report IME ranges without re-encoding a long plain prefix just
        // because the selection reaches into a Unicode suffix.
        let prefix = if range.end >= 256
            && range.start <= range.end
            && let Some(bytes) = self.text.as_bytes().get(..range.end)
        {
            let prefix = ascii_prefix(bytes);
            if prefix == range.end {
                return range;
            }
            prefix
        } else {
            0
        };
        let unicode_at = prefix.min(range.start);
        let before = unicode_at + utf16_report_len(&self.text[unicode_at..range.start]);
        let selected_ascii = prefix.saturating_sub(range.start);
        let selected_unicode = utf16_report_len(&self.text[prefix.max(range.start)..range.end]);
        before..before + selected_ascii + selected_unicode
    }
    pub fn edit(
        &mut self,
        range: Option<Range<usize>>,
        new: &str,
        composing: bool,
        cursor: Option<Range<usize>>,
    ) {
        let replace = range
            .map(|r| from_utf16(&self.text, r, true))
            .or(self.marked.take())
            .unwrap_or_else(|| self.selection.clone());
        self.edit_resolved(replace, new, composing, cursor);
    }

    #[inline(always)]
    fn edit_resolved(
        &mut self,
        replace: Range<usize>,
        new: &str,
        composing: bool,
        cursor: Option<Range<usize>>,
    ) {
        let start = replace.start;
        let end = start + new.len();
        if &self.text[replace.clone()] != new {
            let shortened = new.len() < replace.len();
            if new.len() < LARGE_REPLACEMENT || !overwrite_large_draft(&mut self.text, &replace, new) {
                self.text.replace_range(replace, new);
            }
            self.text_revision = self.text_revision.wrapping_add(1);
            // A deleted large paste must not leave megabytes behind in
            // this or a parked composer. Keep slack for ordinary typing.
            let capacity = self.text.capacity();
            if shortened && capacity >= 64 * 1024 && self.text.len() <= capacity / 4 {
                let spare = if self.text.is_empty() {
                    0
                } else {
                    self.text.len().saturating_mul(2).max(4096)
                };
                self.text.shrink_to(spare);
            }
        }
        self.marked = (composing && !new.is_empty()).then_some(start..end);
        self.reversed = cursor.as_ref().is_some_and(|r| r.start > r.end);
        self.selection = cursor
            .map(|offset| {
                // Composition cursors are queries into the replacement text,
                // not edits. Preserve forward rounding inside a surrogate pair.
                let local = from_utf16(new, offset.start.min(offset.end)..offset.start.max(offset.end), false);
                start + local.start..start + local.end
            })
            .unwrap_or(end..end);
    }
    pub fn paste(&mut self, mut text: String) {
        self.reversed = false;
        let replaced = self.marked.as_ref().unwrap_or(&self.selection);
        if replaced.start != 0 || replaced.end != self.text.len() {
            // A large paste at the front only needs the small remaining
            // suffix. Grow the clipboard buffer exactly and append that
            // suffix instead of growing the old draft while both are live.
            if replaced.start == 0
                && text.len() >= 16 * 1024
                && let Some(suffix) = self.text.get(replaced.end..)
                && suffix.len() <= 4 * 1024
                && let Some(total) = text.len().checked_add(suffix.len())
                && self.text.capacity() < total
                && text.capacity() <= total
            {
                let caret = text.len();
                text.reserve_exact(suffix.len());
                text.push_str(suffix);
                self.text = text;
                self.text_revision = self.text_revision.wrapping_add(1);
                self.marked = None;
                self.selection = caret..caret;
                return;
            }
            // A long, exact-size clipboard replacing a suffix already
            // owns most of the final draft. Do not grow the old draft
            // alongside it when only a short prefix needs to survive.
            let old_capacity = self.text.capacity();
            if old_capacity >= 512 * 1024
                && replaced.end == self.text.len()
                && replaced.start <= PASTE_PREFIX_BYTES
                && self.text.is_char_boundary(replaced.start)
                && text.capacity() == text.len()
                && let Some(total) = replaced.start.checked_add(text.len())
                && total > old_capacity && total - old_capacity <= old_capacity / 2
                && let Some(capacity) = old_capacity.checked_mul(2).filter(|&n| n <= isize::MAX as usize)
            {
                self.paste_large_tail(text, replaced.start, capacity);
                return;
            }
            self.edit(None, &text, false, None);
            return;
        }
        // The platform already handed us an owned buffer. When pasting
        // into an empty draft or replacing all of it, move it directly.
        if self.text != text {
            self.text = text;
            self.text_revision = self.text_revision.wrapping_add(1);
        }
        self.marked = None;
        self.selection = self.text.len()..self.text.len();
    }

    #[cold]
    #[inline(never)]
    fn paste_large_tail(&mut self, mut text: String, prefix: usize, capacity: usize) {
        let mut saved = [0; PASTE_PREFIX_BYTES];
        saved[..prefix].copy_from_slice(&self.text.as_bytes()[..prefix]);
        let saved = std::str::from_utf8(&saved[..prefix]).expect("UTF-8 draft prefix");
        self.text = String::new();
        // Preserve the same amortized reserve for subsequent edits.
        text.reserve_exact(capacity - text.len());
        text.insert_str(0, saved);
        self.text = text;
        self.text_revision = self.text_revision.wrapping_add(1);
        self.marked = None;
        self.selection = self.text.len()..self.text.len();
    }

}
