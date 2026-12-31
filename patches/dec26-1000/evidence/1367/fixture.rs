use opentui::input::strip_ansi_sequences;
use std::hint::black_box;
mod features {pub mod terminal_text {use memchr::memchr2_iter;
pub(crate) fn has_ansi(text: &str) -> bool {
    let bytes = text.as_bytes();
    // In valid UTF-8 every C1 sequence starter is encoded as C2 followed by one of these bytes.
    // Check only possible starters; the same OpenTUI parser still handles all escape forms.
    for (seen, at) in memchr2_iter(b'\x1b', 0xc2, bytes).enumerate() {
        if bytes[at] == b'\x1b' || matches!(bytes[at + 1], 0x90 | 0x98 | 0x9b | 0x9d..=0x9f) {
            return true;
        }
        // Dense non-controls such as non-breaking spaces and © make byte-by-byte
        // search resumptions expensive. The two-byte character just tested was not a starter.
        if seen == 15 {
            return ansi_in_dense_tail(&bytes[at + 2..]);
        }
    }
    false
}
fn ansi_start(lead: u8, following: u8) -> bool {
    let c1 = (following == 0x90) | (following == 0x98) | (following == 0x9b) | (following.wrapping_sub(0x9d) <= 2);
    (lead == b'\x1b') | ((lead == 0xc2) & c1)
}
fn ansi_in_dense_tail(bytes: &[u8]) -> bool {
    let Some((&last, leads)) = bytes.split_last() else { return false };
    let (leads, lead_tail) = leads.as_chunks::<64>();
    let (follows, follow_tail) = bytes[1..].as_chunks::<64>();
    for (leads, follows) in leads.iter().zip(follows) {
        if (0..64).fold(false, |found, i| found | ansi_start(leads[i], follows[i])) {
            return true;
        }
    }
    last == b'\x1b' || lead_tail.iter().zip(follow_tail).any(|(&lead, &follow)| ansi_start(lead, follow))
}
}}
mod old {use super::*; mod retained {use opencode_util::text_boundary;

/// Output retention and request limit, in UTF-16 code units.
pub(super) const LIMIT: usize = 1024 * 1024;
const UTF8_LIMIT: usize = LIMIT * 3;
/// At most this much discarded prefix can be left in front of the live view.
const HEADROOM: usize = 64 * 1024;
const ASCII_BLOCK: usize = 256;

#[derive(Default)]
pub(super) struct Tail {
    buffer: String,
    first: usize,
    units: usize,
    #[cfg(test)]
    moved_bytes: usize,
}

impl Tail {
    pub(super) fn as_str(&self) -> &str {
        &self.buffer[self.first..]
    }

    #[cfg(test)]
    pub(super) fn units(&self) -> usize {
        self.units
    }

    pub(super) fn clear(&mut self) {
        self.buffer.clear();
        self.first = 0;
        self.units = 0;
    }

    /// Append a stripped page and say whether doing so dropped any visible text.
    pub(super) fn push(&mut self, chunk: String) -> bool {
        let units = page_units(&chunk);
        if units >= LIMIT {
            let clipped = units > LIMIT || !self.as_str().is_empty();
            self.first = 0;
            if units > LIMIT {
                self.buffer = text_boundary::tail(&chunk, LIMIT).to_owned();
                self.units = self.buffer.encode_utf16().count();
            } else {
                self.buffer = chunk;
                // Stripping ANSI can leave a much larger allocation than the visible page.
                self.buffer.shrink_to(UTF8_LIMIT);
                self.units = LIMIT;
            }
            return clipped;
        }

        // The first bounded page already owns the output we would otherwise copy.
        // Keep existing reusable storage, and do not adopt a large ANSI-stripping reserve.
        if self.buffer.capacity() == 0
            && chunk.len() >= HEADROOM
            && chunk.capacity() <= UTF8_LIMIT
            && chunk.capacity() - chunk.len() <= HEADROOM
        {
            self.buffer = chunk;
            self.units = units;
            return false;
        }

        self.units += units;
        let clipped = self.units > LIMIT;
        if clipped {
            let excess = self.units - LIMIT;
            if excess >= ASCII_BLOCK {
                // The new page is smaller than the limit, so this many old units are present.
                // A verified ASCII byte is exactly one UTF-16 unit and ends on a scalar boundary.
                let cut = discard_ascii_prefix(&self.buffer.as_bytes()[self.first..self.first + excess]);
                self.first += cut;
                self.units -= cut;
            }
            if self.units > LIMIT {
                // Drop whole scalars even when the cut would bisect a surrogate pair. Advancing the view is cheap;
                // shifting a megabyte of retained shell output for every small poll is not.
                for ch in self.buffer[self.first..].chars() {
                    self.first += ch.len_utf8();
                    self.units -= ch.len_utf16();
                    if self.units <= LIMIT {
                        break;
                    }
                }
            }
        }
        if self.first >= HEADROOM {
            #[cfg(test)]
            {
                self.moved_bytes += self.as_str().len();
            }
            self.buffer.drain(..self.first);
            self.first = 0;
        }

        let needed = self.buffer.len() + chunk.len();
        let capacity = self.buffer.capacity();
        if needed > capacity {
            let target = if clipped || self.first != 0 {
                // Keep room for a batch of small polls without doubling an already saturated buffer.
                needed - self.first + HEADROOM
            } else {
                needed.max((capacity * 2).min(UTF8_LIMIT))
            };
            self.buffer.reserve_exact(target - self.buffer.len());
        }
        self.buffer.push_str(&chunk);
        clipped
    }
}

/// Stop at the first uncertain block. The scalar fallback need not revisit the proved prefix.
#[inline(never)]
fn discard_ascii_prefix(bytes: &[u8]) -> usize {
    let (blocks, rest) = bytes.as_chunks::<ASCII_BLOCK>();
    let mut prefix = 0;
    for block in blocks {
        if !block.is_ascii() {
            return prefix;
        }
        prefix += ASCII_BLOCK;
    }
    if rest.is_ascii() { bytes.len() } else { prefix }
}

/// Each UTF-8 leading byte contributes a UTF-16 unit, and a four-byte
/// lead contributes one more. Count large pages in byte groups without
/// decoding scalars. Stop oversized pages at the first group over budget.
fn page_units(text: &str) -> usize {
    const GROUP: usize = 64;
    if text.len() < 2 * GROUP {
        return text.encode_utf16().take(LIMIT + 1).count();
    }
    let bytes = text.as_bytes();
    let mut prefix = 0;
    if bytes.len() >= 2 * ASCII_BLOCK {
        // Only inspect enough ASCII to prove saturation. Restart the Unicode
        // counter on the first uncertain block, not at the original page start.
        let limit = bytes.len().min(LIMIT + 1);
        prefix = discard_ascii_prefix(&bytes[..limit]);
        if prefix == limit {
            return prefix;
        }
    }
    let (groups, rest) = bytes[prefix..].as_chunks::<GROUP>();
    let count = |bytes: &[u8]| {
        // A single byte contributes at most two; a group always fits in u8.
        usize::from(
            bytes.iter().fold(0u8, |units, &byte| units + u8::from(byte & 0xc0 != 0x80) + u8::from(byte >= 0xf0)),
        )
    };
    // Within the byte budget, the UTF-16 count cannot exceed the byte count.
    if text.len() <= LIMIT {
        return prefix + groups.iter().map(|group| count(group)).sum::<usize>() + count(rest);
    }
    let mut units = prefix;
    for group in groups {
        units += count(group);
        if units > LIMIT {
            return LIMIT + 1;
        }
    }
    (units + count(rest)).min(LIMIT + 1)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn first_wide_page_can_donate_its_allocation() {
        let chunk = "文".repeat(LIMIT / 2);
        let pointer = chunk.as_ptr();
        let mut tail = Tail::default();
        assert!(!tail.push(chunk));
        assert_eq!(tail.as_str().as_ptr(), pointer);
        assert_eq!(tail.units(), LIMIT / 2);
        assert!(!tail.push("more".into()));
        assert_eq!(tail.units(), LIMIT / 2 + 4);
        assert!(tail.as_str().ends_with("more"));
    }

    #[test]
    fn byte_groups_keep_the_exact_utf16_page_count() {
        for padding in [0, 1, 62, 63, 64, 65, 126, 127, 128, 129, 511, 512, 513] {
            for fragment in ["a", "é", "文", "🧪", "e\u{0301}", "🧪\u{200d}🧑", "é\n"] {
                let page = format!("{}{fragment}{}", "x".repeat(padding), fragment.repeat(37));
                assert_eq!(page_units(&page), page.encode_utf16().count());
            }
        }
        assert_eq!(page_units(&"x".repeat(LIMIT)), LIMIT);
        assert_eq!(page_units(&"🧪".repeat(LIMIT)), LIMIT + 1);
        let within_budget = "文".repeat(LIMIT / 2);
        assert!(within_budget.len() > LIMIT);
        assert_eq!(page_units(&within_budget), LIMIT / 2);
        let just_over = format!("{}a", "x".repeat(LIMIT));
        assert_eq!(page_units(&just_over), LIMIT + 1);
    }

    #[test]
    fn page_count_skips_only_complete_ascii_before_a_mixed_suffix() {
        for at in [251, 255, 256, 257, 510, 511, 512, 513, 767, 768, 1023] {
            for suffix in ["é", "京", "⛵", "🧪", "\r\n🧭"] {
                let page = format!("{}{suffix}{}", "x".repeat(at), "y".repeat(1100));
                assert_eq!(page_units(&page), page.encode_utf16().count());
            }
        }
        for at in [LIMIT - 3, LIMIT - 1, LIMIT, LIMIT + 1] {
            let page = format!("{}🧪", "x".repeat(at));
            assert_eq!(page_units(&page), page.encode_utf16().take(LIMIT + 1).count());
        }
    }

    #[test]
    fn block_trim_keeps_exact_scalar_boundaries_on_mixed_pages() {
        for (preceding, character) in [(254, "é"), (255, "🧭"), (256, "€"), (511, "🧭"), (512, "é")] {
            for cut in preceding - 1..=preceding + 4 {
                let mut old = "p".repeat(preceding);
                old.push_str(character);
                old.push_str(&"o".repeat(LIMIT - preceding - character.encode_utf16().count()));
                let page = "x".repeat(cut);
                let mut combined = old.clone();
                combined.push_str(&page);
                let mut tail = Tail::default();
                assert!(!tail.push(old));
                assert!(tail.push(page));
                let expect = text_boundary::tail(&combined, LIMIT);
                assert_eq!(tail.as_str().as_bytes(), expect.as_bytes());
                assert_eq!(tail.units(), expect.encode_utf16().count());
            }
        }
    }

    #[test]
    fn small_polls_do_not_shift_the_retained_log_every_time() {
        let mut tail = Tail::default();
        assert!(!tail.push("x".repeat(LIMIT)));
        let mut expected = String::new();
        const PAGE: usize = 2048;
        for i in 0..LIMIT / PAGE {
            let chunk = char::from(b'a' + (i % 26) as u8).to_string().repeat(PAGE);
            expected.push_str(&chunk);
            assert!(tail.push(chunk));
            assert_eq!(tail.units(), LIMIT);
            assert_eq!(tail.as_str().len(), LIMIT);
            assert!(tail.buffer.capacity() <= LIMIT + HEADROOM);
        }
        assert_eq!(tail.as_str(), expected);
        let old = (LIMIT / PAGE) * (LIMIT - PAGE);
        assert_eq!(tail.moved_bytes, (LIMIT / HEADROOM) * (LIMIT - PAGE));
        assert!(tail.moved_bytes < old / 16);
        eprintln!("retained bytes shifted: {old} -> {}", tail.moved_bytes);
    }

    #[test]
    fn stale_prefix_never_changes_unicode_tail_or_clear() {
        let mut tail = Tail::default();
        let mut reference = "😀€é\n".repeat(LIMIT / 5);
        let expected = text_boundary::tail(&reference, LIMIT).to_owned();
        tail.push(std::mem::take(&mut reference));
        reference = expected;
        let pages = ["€é\n".repeat(593), "😀x\n".repeat(287), "🧭".repeat(991), "ß".repeat(161)];
        for chunk in pages.iter().cycle().take(96) {
            let joined = format!("{reference}{chunk}");
            reference = text_boundary::tail(&joined, LIMIT).to_owned();
            assert_eq!(tail.push(chunk.clone()), reference.len() < joined.len());
            assert_eq!(tail.as_str(), reference);
            assert_eq!(tail.units(), reference.encode_utf16().count());
            assert!(tail.first < HEADROOM);
            assert!(tail.buffer.capacity() <= UTF8_LIMIT + HEADROOM);
        }
        assert!(tail.moved_bytes > 0);
        tail.clear();
        assert!(!tail.push("fresh🌊".into()));
        assert_eq!(tail.as_str(), "fresh🌊");
        assert_eq!(tail.units(), 7);
    }
}

} use retained::{LIMIT,Tail};
#[derive(Default)]
pub(crate) struct Output {
    tail: Tail,
    truncated: bool,
    cursor: i64,
    reading: Reading,
}

#[derive(Default, PartialEq)]
enum Reading {
    #[default]
    Idle,
    Running,
    ThenDrain,
}

/// A completed batch of shell pages.
pub(crate) struct Pages {
    chunks: Vec<String>,
    cursor: i64,
    skipped: bool,
    more: bool,
}

pub(crate) struct Finished {
    /// Continue draining after a concurrent request or an exhausted batch budget.
    pub(crate) again: bool,
    /// Visible text changed, or the clipped-output notice became visible.
    pub(crate) changed: bool,
}
impl Output {
pub(crate) fn finish(&mut self, Pages { chunks, cursor, skipped, more }: Pages) -> Finished {
        let mut changed = skipped && (!self.truncated || !self.tail.as_str().is_empty());
        if skipped {
            self.tail.clear();
        }
        for chunk in chunks {
            // The retained tail has already been stripped: a new page cannot continue an escape from it.
            let chunk =
                if crate::features::terminal_text::has_ansi(&chunk) { strip_ansi_sequences(&chunk) } else { chunk };
            if chunk.is_empty() {
                continue;
            }
            changed = true;
            self.truncated |= self.tail.push(chunk);
        }
        self.truncated |= skipped;
        self.cursor = cursor;
        let requested = std::mem::take(&mut self.reading) == Reading::ThenDrain;
        Finished { again: requested || more, changed }
    }
}
fn discard_before_full_page(chunks: &mut Vec<String>, page: &str, skipped: &mut bool) {
    if !page.is_ascii() || crate::features::terminal_text::has_ansi(page) {
        return;
    }
    debug_assert!(page.len() >= LIMIT);
    *skipped = *skipped || page.len() > LIMIT
        || chunks.iter().any(|page| {
            !page.is_empty()
                && (!crate::features::terminal_text::has_ansi(page) || !strip_ansi_sequences(page).is_empty())
        });
    chunks.clear();
}
#[test]
fn full_ascii_page_prunes_only_text_that_the_ui_would_clip() {
        let full = "x".repeat(LIMIT);
        let sentinel = "final🌊".to_owned();
        for prefix in ["", "\x1b[m", "\u{9d}unfinished", "before", "😀\x1b[", "é\x1b[m"] {
            for later in ["", "終", "\x1b[m"] {
                for prior in ["", "previous🌊"] {
                    for skip in [false, true] {
                        let mut before = Output::default();
                        let mut after = Output::default();
                        for output in [&mut before, &mut after] {
                            output.finish(Pages { chunks: vec![prior.into()], cursor: 7, skipped: false, more: false });
                            output.reading = Reading::ThenDrain;
                        }
                        let raw = vec![prefix.into(), full.clone(), later.into(), sentinel.clone()];
                        let expected = before.finish(Pages { chunks: raw.clone(), cursor: 19, skipped: skip, more: false });
                        let mut chunks = Vec::new();
                        let mut skipped = skip;
                        for page in raw {
                            if page.is_empty() {
                                continue;
                            }
                            if page.len() >= LIMIT && !chunks.is_empty() {
                                discard_before_full_page(&mut chunks, &page, &mut skipped);
                            }
                            chunks.push(page);
                        }
                        let actual = after.finish(Pages { chunks, cursor: 19, skipped, more: false });
                        assert_eq!(after.tail.as_str(), before.tail.as_str());
                        assert_eq!(after.tail.units(), before.tail.units());
                        assert_eq!(after.truncated, before.truncated);
                        assert_eq!(after.cursor, before.cursor);
                        assert_eq!((actual.changed, actual.again), (expected.changed, expected.again));
                        assert!(after.reading == Reading::Idle);
                    }
                }
            }
        }

        // A raw page at the byte limit is not necessarily a full visible page.
        for page in ["文".repeat(LIMIT / 3 + 1), "\x1b[m".repeat(LIMIT / 3 + 1)] {
            let mut chunks = vec!["still visible".to_owned()];
            let mut skipped = false;
            discard_before_full_page(&mut chunks, &page, &mut skipped);
            assert_eq!(chunks, ["still visible"]);
            assert!(!skipped);
        }
    }
pub fn produce(raw: impl IntoIterator<Item=String>, skipped:bool)->Pages{
 let mut chunks=Vec::new();let mut skipped=skipped;
for chunk in raw {if !chunk.is_empty(){chunks.push(chunk)}}
 Pages{chunks,cursor:100,skipped,more:false}
 }
 pub fn produce_new(raw:impl IntoIterator<Item=String>,mut skipped:bool)->Pages {
     let mut chunks=Vec::new();
     for chunk in raw {if !chunk.is_empty(){if chunk.len()>=LIMIT && !chunks.is_empty(){discard_before_full_page(&mut chunks,&chunk,&mut skipped);}chunks.push(chunk);}}
     Pages{chunks,cursor:100,skipped,more:false}
 }
 pub fn seed(text:String)->Output{let mut out=Output::default();if !text.is_empty(){out.tail.push(text);}out}
 pub fn out(out:&Output)->(&str,bool,i64){(out.tail.as_str(),out.truncated,out.cursor)}
 pub fn apply(out:&mut Output,pages:Pages)->(bool,bool){let f=out.finish(pages);(f.changed,f.again)}
 }
 const LIMIT:usize=1<<20;
fn page(k:&str,size:usize)->String{match k{
"ascii"=>"x".repeat(size),"unicode"=>"文".repeat(size),"emoji"=>"😀".repeat(size/2),"ansi"=>"\x1b[31mhello\x1b[0m".repeat(size/14),"ansi-null"=>"\x1b[m".repeat(size/3),_=>panic!()}}
#[test]fn equivalent_batches(){
 for k in ["ascii","unicode","emoji","ansi","ansi-null"]{
  for n in [1,2,3,4]{for size in [64,LIMIT-1,LIMIT,LIMIT+1]{
   let raw=(0..n).map(|_|page(k,size)).collect::<Vec<_>>();
   for initial in ["", "😀x"] {for skipped in [false,true] {
    let init=if initial.is_empty(){String::new()}else{initial.repeat(LIMIT/3)};
    let mut a=old::seed(init.clone());let mut b=old::seed(init);
    let ar=old::apply(&mut a,old::produce(raw.clone(),skipped));let br=old::apply(&mut b,old::produce_new(raw.clone(),skipped));
    assert_eq!(ar,br,"{k},{n},{size},{skipped}");assert_eq!(old::out(&a),old::out(&b),"{k},{n},{size},{skipped}");
   }}
  }}
 }
}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let n:usize=a[2].parse().unwrap();let size:usize=a[3].parse().unwrap();let k=&a[4];let loops:usize=a[5].parse().unwrap();let existing=a[6]=="oldtail";
 let prototype=page(k,size);let seed=if existing{"p".repeat(LIMIT)}else{String::new()};
 let before=memory();let mut prod=0u128;let mut finish=0u128;
 for _ in 0..loops{
  if old{
   let mut out=old::seed(seed.clone());
   let t=std::time::Instant::now();let pages=old::produce((0..n).map(|_|black_box(&prototype).clone()),false);prod+=t.elapsed().as_nanos();
   let t=std::time::Instant::now();black_box(old::apply(&mut out,pages));finish+=t.elapsed().as_nanos();black_box(old::out(&out));
  }else{
   let mut out=old::seed(seed.clone());
   let t=std::time::Instant::now();let pages=old::produce_new((0..n).map(|_|black_box(&prototype).clone()),false);prod+=t.elapsed().as_nanos();
   let t=std::time::Instant::now();black_box(old::apply(&mut out,pages));finish+=t.elapsed().as_nanos();black_box(old::out(&out));
  }
 }
 let after=memory();println!("{prod} {finish} {} {} {} {}",before.0,before.1,after.0,after.1);
}
