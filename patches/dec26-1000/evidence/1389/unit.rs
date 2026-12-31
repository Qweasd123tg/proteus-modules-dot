use std::hash::{BuildHasher, BuildHasherDefault, DefaultHasher};
use std::sync::Arc;
use regex::{Regex, RegexBuilder};
#[derive(Clone, Copy, PartialEq, Eq, Debug)] struct MessageKey(u32);
#[derive(Clone, Debug)]
pub struct FindPattern {
    pub key: String,
    regex: Arc<Regex>,
}

impl PartialEq for FindPattern {
    fn eq(&self, other: &Self) -> bool {
        self.key == other.key
    }
}

impl Eq for FindPattern {}

impl FindPattern {
    pub fn compile(key: String) -> Option<Self> {
        let regex = RegexBuilder::new(&regex::escape(&key)).case_insensitive(true).build().ok()?;
        Some(Self { key, regex: Arc::new(regex) })
    }

    /// Test visibility without counting or collecting every match.
    pub fn is_match(&self, text: &str) -> bool {
        self.regex.is_match(text)
    }

    pub fn count(&self, text: &str) -> usize {
        if text.len() >= 128
            && let &[needle] = self.regex.as_str().as_bytes()
            && let Some(count) = self.count_dense_literal(text, needle)
        {
            return count;
        }
        self.regex.find_iter(text).count()
    }

    // Keep the general Regex loop separate from the bulk path.
    #[inline(never)]
    fn count_dense_literal(&self, mut text: &str, needle: u8) -> Option<usize> {
        let (lower, upper) = (needle.to_ascii_lowercase(), needle.to_ascii_uppercase());
        const BLOCK: usize = 4096;
        let looks_dense = |bytes: &[u8]| {
            if bytes.len() < 128 {
                return false;
            }
            let head = &bytes[..bytes.len().min(512)];
            // Prove enough actual matches to pay for counting the full block,
            // not merely that a match was found near a sampled boundary.
            let enough = bytes.len().min(BLOCK).div_ceil(96).max(4);
            let mut hits = memchr::memchr2_iter(lower, upper, head);
            hits.nth(3).is_some_and(|at| at < 128) && (enough == 4 || hits.nth(enough - 5).is_some())
        };
        let bytes = text.as_bytes();
        if !looks_dense(bytes) || (bytes.len() > BLOCK && !looks_dense(&bytes[bytes.len() / 2..])) {
            return None;
        }
        // A one-byte literal matches one character and has no overlap or
        // context. Count ASCII blocks in bulk, keeping Regex for Unicode and
        // sparse blocks. Bound each probe's effect if only one region is dense.
        let mut count = 0;
        let mut dense = true;
        loop {
            let (part, rest) = text.split_at(text.floor_char_boundary(BLOCK));
            count += if dense && part.is_ascii() {
                let bytes = part.as_bytes();
                let count = memchr::memchr_iter(lower, bytes).count();
                if lower == upper { count } else { count + memchr::memchr_iter(upper, bytes).count() }
            } else {
                self.regex.find_iter(part).count()
            };
            if rest.is_empty() {
                return Some(count);
            }
            dense = looks_dense(rest.as_bytes());
            text = rest;
        }
    }
}

struct ShownEntry {
    seen: bool,
    pattern_key: String,
    text: u64,
    linked: bool,
    conceal: bool,
    hyperlinks: bool,
    has_claimed: bool,
    count: usize,
}

impl ShownEntry {
    fn matches(&self, pattern: &FindPattern, text: u64, conceal: bool, links: bool) -> bool {
        self.pattern_key == pattern.key && (self.text, self.conceal, self.hyperlinks) == (text, conceal, links)
    }
}

/// Sparse transcript order. Cold Markdown alone needs a copy for parsing outside the store read.
/// An unresolved entry without source needs a real plugin mount to settle the count.
enum PartCount {
    Known(usize),
    Pending { text: u64, source: Option<String>, physical: Option<MessageKey> },
}

struct CachedBlock {
    text: String,
    claimed: bool,
}

/// An unmounted part's shown blocks, for the source whose hash is `text`. `linked` parts mention a session, whose
/// title can change; `sized` ones have a fence a renderer classified at the terminal's width.
struct CachedBlocks {
    seen: bool,
    /// The current query only. Query changes keep the parse and invalidate the count.
    count: Option<(bool, usize)>,
    text: u64,
    /// The exact physical assistant row at the completed source scan.
    physical: Option<MessageKey>,
    linked: bool,
    sized: bool,
    conceal: bool,
    hyperlinks: bool,
    blocks: Vec<CachedBlock>,
}

fn markdown_count(
    source: &str,
    physical: Option<MessageKey>,
    certified: bool,
    pattern: &FindPattern,
    conceal: bool,
    links: bool,
    shown: Option<&mut ShownEntry>,
    parsed: Option<&mut CachedBlocks>,
) -> PartCount {
    let text = if certified && physical.is_some() {
        parsed.as_ref().filter(|entry| entry.physical == physical)
            .map_or_else(|| digest(source), |entry| entry.text)
    } else {
        digest(source)
    };
    let mut parsed = parsed.filter(|entry| (entry.text, entry.conceal, entry.hyperlinks) == (text, conceal, links));
    if let Some(entry) = parsed.as_mut() {
        entry.seen = true;
        entry.physical = physical;
    }
    if let Some(entry) = shown.filter(|entry| entry.matches(pattern, text, conceal, links)) {
        entry.seen = true;
        if !entry.has_claimed {
            return PartCount::Known(entry.count);
        }
    }
    let Some(entry) = parsed else { return PartCount::Pending { text, source: Some(source.to_owned()), physical } };
    match *entry.count.get_or_insert_with(|| scan_cached_blocks(&entry.blocks, pattern)) {
        (false, count) => PartCount::Known(count),
        (true, _) => PartCount::Pending { text, source: None, physical },
    }
}

fn old_count(
    source: &str,
    pattern: &FindPattern,
    conceal: bool,
    links: bool,
    shown: Option<&mut ShownEntry>,
    parsed: Option<&mut CachedBlocks>,
) -> PartCount {
    let text = digest(source);
    let mut parsed = parsed.filter(|entry| (entry.text, entry.conceal, entry.hyperlinks) == (text, conceal, links));
    if let Some(entry) = parsed.as_mut() {
        entry.seen = true;
    }
    if let Some(entry) = shown.filter(|entry| entry.matches(pattern, text, conceal, links)) {
        entry.seen = true;
        if !entry.has_claimed {
            return PartCount::Known(entry.count);
        }
    }
    let Some(entry) = parsed else { return PartCount::Pending { text, source: Some(source.to_owned()), physical: None } };
    match *entry.count.get_or_insert_with(|| scan_cached_blocks(&entry.blocks, pattern)) {
        (false, count) => PartCount::Known(count),
        (true, _) => PartCount::Pending { text, source: None, physical: None },
    }
}

fn digest(text: &str) -> u64 {
    BuildHasherDefault::<DefaultHasher>::default().hash_one(text)
}

fn scan_cached_blocks(blocks: &[CachedBlock], pattern: &FindPattern) -> (bool, usize) {
    let mut has_claimed_match = false;
    let mut total = 0usize;
    for block in blocks {
        let count = pattern.count(&block.text);
        if block.claimed && count > 0 {
            has_claimed_match = true;
        }
        total += count;
    }
    (has_claimed_match, total)
}


pub fn find_pattern(query: &str) -> Option<FindPattern> {
    FindPattern::compile(find_key(query)?)
}

pub fn find_key(query: &str) -> Option<String> {
    let trimmed = query.trim();
    if trimmed.is_empty() {
        return None;
    }
    // Lowercased so queries that differ only in case compare equal by key. A character whose
    // lowercase form expands (such as İ -> i + U+0307) stays as typed so case-folding matches it.
    Some(
        trimmed
            .chars()
            .map(|ch| {
                let mut lower = ch.to_lowercase();
                match (lower.next(), lower.next()) {
                    (Some(folded), None) => folded,
                    _ => ch,
                }
            })
            .collect(),
    )
}
fn block(source: &str, claimed: bool) -> CachedBlocks {
        CachedBlocks {
            seen: false,
            count: None,
            text: digest(source),
 physical: None,
            linked: false,
            sized: false,
            conceal: true,
            hyperlinks: false,
            blocks: vec![CachedBlock { text: source.to_owned(), claimed }],
        }
    }
    #[test]
    fn cached_digest_is_reusable_only_for_the_same_certified_text_row() {
        let source = format!("{} needle", "α ".repeat(40_000));
        let edited = format!("{} other!", "α ".repeat(40_000));
        assert_eq!(source.len(), edited.len());
        let key = MessageKey(1);
        let other_key = MessageKey(2);
        let needle = find_pattern("needle").unwrap();
        let other = find_pattern("other!").unwrap();
        let mut entry = block(&source, false);
        entry.physical = Some(key);
        assert!(matches!(
            markdown_count(&source, Some(key), true, &needle, true, false, None, Some(&mut entry)),
            PartCount::Known(1)
        ));
        entry.count = None;
        assert!(matches!(
            markdown_count(&source, Some(key), true, &other, true, false, None, Some(&mut entry)),
            PartCount::Known(0)
        ));
        // Same logical anchor, different physical data. A warm session cannot conflate duplicates.
        assert!(matches!(
            markdown_count(&edited, Some(other_key), true, &needle, true, false, None, Some(&mut entry)),
            PartCount::Pending { source: Some(text), physical: Some(id), .. } if text == edited && id == other_key
        ));
        // Same physical row, but an edit, batch, or rebind invalidated the completed source scan.
        assert!(matches!(
            markdown_count(&edited, Some(key), false, &needle, true, false, None, Some(&mut entry)),
            PartCount::Pending { source: Some(text), .. } if text == edited
        ));
        // Uncertifiable parts (including compaction) always use the source digest.
        assert!(matches!(
            markdown_count(&edited, None, true, &needle, true, false, None, Some(&mut entry)),
            PartCount::Pending { source: Some(text), .. } if text == edited
        ));
        // Parse settings have the same invalidation semantics.
        assert!(matches!(
            markdown_count(&source, Some(key), true, &needle, false, false, None, Some(&mut entry)),
            PartCount::Pending { source: Some(text), .. } if text == source
        ));
    }


#[test] fn sizes(){
struct Old{seen:bool,count:Option<(bool,usize)>,text:u64,linked:bool,sized:bool,conceal:bool,hyperlinks:bool,blocks:Vec<CachedBlock>}
println!("CachedBlocks: {} -> {} B",std::mem::size_of::<Old>(),std::mem::size_of::<CachedBlocks>());
}
