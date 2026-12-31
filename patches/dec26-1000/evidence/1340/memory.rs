use std::io::{self,Write,BufWriter}; use std::hint::black_box; use std::time::Instant; use memchr::memmem::Finder; const SAVED_MATCH_OFFSETS:usize=32; const BULK_MATCH_BYTES:usize=32*1024; const LARGE_EDIT_BYTES:usize=256*1024;
#[cold]
#[inline(never)]
fn wide_edit_prefix(
    content: &str,
    needle: &str,
    offsets: &mut [usize; SAVED_MATCH_OFFSETS],
) -> Option<(usize, usize)> {
    // A nonempty valid UTF-8 needle cannot start with a continuation byte.
    // The byte finder's non-overlap therefore matches str::match_indices.
    let finder = Finder::new(needle.as_bytes());
    let mut found = finder.find_iter(content.as_bytes());
    for (index, saved) in offsets.iter_mut().enumerate() {
        let Some(offset) = found.next() else {
            return Some((index, content.len()));
        };
        *saved = offset;
    }
    match found.next() {
        // A dense cluster at the beginning has no useful prefix to skip.
        // After a small probe, keep its original iterator and writer path.
        Some(offset) if offset < 16 * 1024 => None,
        next => Some((offsets.len(), next.unwrap_or(content.len()))),
    }
}

#[test]
fn wide_edit_prefix_preserves_exact_nonoverlapping_offsets_and_resume() {
    for needle in ["fn anchor()", "запись語🦀", "aaaaaaaaa", "nul\0token"] {
        for count in [0, 1, 9, 31, 32, 33, 64] {
            let filler = "other fixture rows and text\n".repeat(13_000);
            let content = format!(
                "first\n{filler}{}last\n{filler}",
                format!("{needle}{needle} abc\n").repeat(count)
            );
            let expected: Vec<_> = content
                .match_indices(needle)
                .map(|(offset, _)| offset)
                .collect();
            let mut offsets = [0; SAVED_MATCH_OFFSETS];
            let (saved, restart) = wide_edit_prefix(&content, needle, &mut offsets).unwrap();
            let actual: Vec<_> = offsets[..saved]
                .iter()
                .copied()
                .chain(
                    content[restart..]
                        .match_indices(needle)
                        .map(|(offset, _)| restart + offset),
                )
                .collect();
            assert_eq!(actual, expected);
            assert_eq!(
                restart,
                expected
                    .get(SAVED_MATCH_OFFSETS)
                    .copied()
                    .unwrap_or(content.len())
            );
        }
    }
}

#[test]
fn clustered_early_edits_keep_the_regular_iterator() {
    let content = "fn repeated_source_anchor()\n".repeat(20_000);
    let mut offsets = [0; SAVED_MATCH_OFFSETS];
    assert!(wide_edit_prefix(&content, "fn repeated_source_anchor()", &mut offsets).is_none());
}

#[inline(never)]
fn replace_ascii_byte(content: String, old: u8, new: u8) -> Vec<u8> {
    // Both bytes come from one-byte UTF-8 strings. Change only their ASCII
    // lanes, in place; the mask keeps the hot loop branch-free.
    let mut bytes = content.into_bytes();
    let delta = old ^ new;
    for byte in &mut bytes {
        *byte ^= 0_u8.wrapping_sub(u8::from(*byte == old)) & delta;
    }
    bytes
}

fn should_reuse_dense_input(bytes: usize, needle: &str, replacement: &str, count: usize) -> bool {
    // Keep the library's fast single-byte substitution and very short,
    // tightly repeated multibyte cases. The general finder restarts at each hit.
    bytes >= LARGE_EDIT_BYTES
        && ((needle.len() == 1 && replacement.is_empty())
            || (needle.len() >= 4 && bytes / count >= 32))
}

#[inline(never)]
fn delete_spaced_ascii(content: String, old: u8) -> Vec<u8> {
    // The caller supplies a one-byte UTF-8 match. Jump over unchanged
    // spans and compact them in the original allocation.
    let mut bytes = content.into_bytes();
    let mut read = 0;
    let mut written = 0;
    while let Some(offset) = memchr::memchr(old, &bytes[read..]) {
        let end = read + offset;
        if read != written && offset != 0 {
            bytes.copy_within(read..end, written);
        }
        written += offset;
        read = end + 1;
    }
    if read != written {
        bytes.copy_within(read.., written);
        bytes.truncate(written + bytes.len() - read);
    }
    bytes
}

#[test]
fn spaced_ascii_deletion_reuses_the_owned_buffer() {
    for block in ["x".to_owned(), "aé中🦀".repeat(16), "longer text".repeat(64)] {
        let repetitions = 512 * 1024 / (block.len() + 1);
        let text = format!("{block}\t").repeat(repetitions);
        let expected = text.replace('\t', "");
        let ptr = text.as_ptr();
        let bytes = delete_spaced_ascii(text, b'\t');
        assert_eq!(bytes, expected.as_bytes());
        assert_eq!(bytes.as_ptr(), ptr);
    }
}

/// Dense, equal-width edits never move the unmodified bytes. Find a bounded
/// batch against the original suffix before writing any of its matches, so
/// the finder can advance through hits without restarting for each one.
#[inline(never)]
fn replace_dense_equal(
    content: String,
    needle: &str,
    replacement: &str,
    known: &[usize],
    resume: usize,
) -> Vec<u8> {
    debug_assert!(!needle.is_empty() && needle.len() == replacement.len());
    let mut bytes = content.into_bytes();
    let needle = needle.as_bytes();
    let replacement = replacement.as_bytes();
    let finder = Finder::new(needle);
    let mut read = 0;
    for &at in known {
        bytes[at..at + needle.len()].copy_from_slice(replacement);
        read = at + needle.len();
    }
    read = read.max(resume);
    let mut offsets = [0usize; 256];
    loop {
        let mut found = finder.find_iter(&bytes[read..]);
        let mut count = 0;
        for (slot, at) in offsets.iter_mut().zip(&mut found) {
            *slot = at;
            count += 1;
        }
        if count == 0 {
            break;
        }
        for &at in &offsets[..count] {
            let at = read + at;
            bytes[at..at + needle.len()].copy_from_slice(replacement);
        }
        if count < offsets.len() {
            break;
        }
        read += offsets[count - 1] + needle.len();
    }
    bytes
}

fn replace_nongrowing(
    content: String,
    needle: &str,
    replacement: &str,
    known: &[usize],
    resume: usize,
) -> Vec<u8> {
    debug_assert!(!needle.is_empty() && replacement.len() <= needle.len());
    let needle = needle.as_bytes();
    let replacement = replacement.as_bytes();
    let mut bytes = content.into_bytes();
    if let ([old], []) = (needle, replacement) {
        bytes.retain(|byte| byte != old);
        return bytes;
    }

    // UTF-8 substring boundaries agree with the byte finder: a valid,
    // nonempty UTF-8 string never starts with a continuation byte.
    let finder = Finder::new(needle);
    let mut read = 0;
    let mut written = 0;
    let compact = |bytes: &mut [u8], read: usize, written: usize, start: usize| {
        let unchanged = start - read;
        if read != written && unchanged != 0 {
            bytes.copy_within(read..start, written);
        }
        let written = written + unchanged;
        bytes[written..written + replacement.len()].copy_from_slice(replacement);
        (start + needle.len(), written + replacement.len())
    };
    // The validation/count pass already proved these absolute non-overlapping
    // positions. Do not search their prefix again. A wide prefix proof also
    // supplies the first unsaved match (or the end of the source).
    for &start in known {
        (read, written) = compact(&mut bytes, read, written, start);
    }
    let mut search = read.max(resume);
    while let Some(offset) = finder.find(&bytes[search..]) {
        (read, written) = compact(&mut bytes, read, written, search + offset);
        search = read;
    }
    // The replacement never grows. Every destination ends at or before
    // the unread suffix, including when replacement contains the needle.
    if read != written {
        bytes.copy_within(read.., written);
        bytes.truncate(written + bytes.len() - read);
    }
    bytes
}

#[test]
fn dense_nongrowing_edit_resumes_after_saved_matches() {
    for (needle, replacement) in [("anchorXX", "short"), ("запись語🦀", "é"), ("aaaa", "aa")] {
        for count in [1, 31, 32, 33, 64, 1024] {
            for leading in [0, 768 * 1024] {
                let text = format!(
                    "{}{}{}",
                    "x".repeat(leading),
                    format!("{needle} tail\n").repeat(count),
                    "x".repeat(768 * 1024),
                );
                let mut offsets = [0; SAVED_MATCH_OFFSETS];
                let (saved, base) = wide_edit_prefix(&text, needle, &mut offsets).unwrap_or_else(|| {
                    let mut saved = 0;
                    for ((offset, _), slot) in text.match_indices(needle).zip(&mut offsets) {
                        *slot = offset;
                        saved += 1;
                    }
                    (saved, 0)
                });
                let expected = text.replace(needle, replacement);
                let ptr = text.as_ptr();
                let actual = replace_nongrowing(text, needle, replacement, &offsets[..saved], base);
                assert_eq!(actual, expected.as_bytes());
                assert_eq!(actual.as_ptr(), ptr);
            }
        }
    }
}

// Preserve the original writer's iterator type in every ordinary or early
// dense edit; only late resumed iterators need absolute offset translation.
#[cold]
#[inline(never)]
fn write_replacements_from_suffix<'a>(
    target: impl Write,
    content: &str,
    prefix: impl Iterator<Item = (usize, &'a str)>,
    suffix: impl Iterator<Item = (usize, &'a str)>,
    base: usize,
    replacement: &str,
) -> io::Result<()> {
    write_replacements(
        target,
        content,
        prefix.chain(suffix.map(|(offset, text)| (base + offset, text))),
        replacement,
    )
}

/// Расширенный результат не хранится целиком. Ошибка отложенной записи
/// должна вернуться до публикации временного файла.
fn write_replacements<'a>(
    target: impl Write,
    content: &str,
    matches: impl Iterator<Item = (usize, &'a str)>,
    replacement: &str,
) -> io::Result<()> {
    let mut out = BufWriter::new(target);
    let mut cursor = 0;
    for (offset, matched) in matches {
        let prefix = &content.as_bytes()[cursor..offset];
        out.write_all(prefix)?;
        out.write_all(replacement.as_bytes())?;
        cursor = offset + matched.len();
    }
    let tail = &content.as_bytes()[cursor..];
    out.write_all(tail)?;
    out.flush()
}
fn old(mut content:String,old_string:&str,new_string:&str,mut target:impl Write)->io::Result<(usize,usize)>{let replace_all=true;
        let mut offsets = [0; SAVED_MATCH_OFFSETS];
        let (matches, match_base, saved) = if content.len() >= 512 * 1024
            && (8..=128).contains(&old_string.len())
            && let Some((saved, base)) = wide_edit_prefix(&content, old_string, &mut offsets)
        {
            (content[base..].match_indices(old_string), base, saved)
        } else {
            let mut matches = content.match_indices(old_string);
            let Some((first, _)) = matches.next() else {
                return Ok((0, 0));
            };
            offsets[0] = first;
            let mut saved = 1;
            if replace_all {
                for (slot, (offset, _)) in offsets[1..].iter_mut().zip(&mut matches) {
                    *slot = offset;
                    saved += 1;
                }
            }
            (matches, 0, saved)
        };
        if saved == 0 {
            return Ok((0, 0));
        }
        let remaining = match old_string.as_bytes() {
            &[byte] if content.len() - offsets[saved - 1] > BULK_MATCH_BYTES => {
                // A one-byte UTF-8 string is ASCII, and that byte cannot be
                // part of a multibyte character. Count the unsaved suffix
                // in bulk, leaving the original iterator for the writer.
                let suffix = &content.as_bytes()[offsets[saved - 1] + 1..];
                memchr::memchr_iter(byte, suffix).count()
            }
            _ => matches.clone().count(),
        };
        let replacements = saved + remaining;
let bytes_written=content.len()-replacements*old_string.len()+replacements*new_string.len();
        let sparse_large = bytes_written >= LARGE_EDIT_BYTES && replacements <= 32;
        let written = if old_string == new_string {
            // Keep the validated match count and atomic commit, but do not
            // reconstruct bytes that the replacement leaves unchanged.
            target.write_all(content.as_bytes())
        } else if replacements > 1 && new_string.len() <= old_string.len() && !sparse_large {
            if content.len() >= LARGE_EDIT_BYTES
                && let ([old], [new]) = (old_string.as_bytes(), new_string.as_bytes())
            {
                let bytes = replace_ascii_byte(std::mem::take(&mut content), *old, *new);
                debug_assert_eq!(bytes.len(), bytes_written);
                target.write_all(&bytes)
            } else if content.len() >= 512 * 1024
                && old_string.len() >= 8
                && old_string.len() == new_string.len()
                && content.len() / replacements < 32
            {
                let bytes = replace_dense_equal(
                    std::mem::take(&mut content),
                    old_string,
                    new_string,
                    &offsets[..saved],
                    match_base,
                );
                debug_assert_eq!(bytes.len(), bytes_written);
                target.write_all(&bytes)
            } else if should_reuse_dense_input(content.len(), old_string, new_string, replacements)
            {
                let bytes = if content.len() / replacements >= 128
                    && let ([old], []) = (old_string.as_bytes(), new_string.as_bytes())
                {
                    delete_spaced_ascii(std::mem::take(&mut content), *old)
                } else {
                    replace_nongrowing(
                        std::mem::take(&mut content),
                        old_string,
                        new_string,
                        &offsets[..saved],
                        match_base,
                    )
                };
                debug_assert_eq!(bytes.len(), bytes_written);
                target.write_all(&bytes)
            } else {
                let replaced = content.replace(old_string, new_string);
                #[cfg(test)]
                MATERIALIZED_EDIT_BYTES.with(|bytes| bytes.set(replaced.len()));
                target.write_all(replaced.as_bytes())
            }
        } else if match_base != 0 && replacements > saved {
            write_replacements_from_suffix(
                &mut target,
                &content,
                offsets[..saved].iter().map(|&offset| (offset, old_string)),
                matches.take(replacements - saved),
                match_base,
                new_string,
            )
        } else if let [byte] = old_string.as_bytes()
            && replacements > saved
            && content.len() - offsets[saved - 1] > BULK_MATCH_BYTES
        {
            // As in the count above, a one-byte UTF-8 needle is ASCII; its byte hits are character boundaries.
            let base = offsets[saved - 1] + 1;
            let suffix = memchr::memchr_iter(*byte, &content.as_bytes()[base..])
                .take(replacements - saved)
                .map(|pos| (base + pos, old_string));
            write_replacements(
                &mut target,
                &content,
                offsets[..saved].iter().map(|&offset| (offset, old_string)).chain(suffix),
                new_string,
            )
        } else {
            write_replacements(
                &mut target,
                &content,
                offsets[..saved]
                    .iter()
                    .map(|&offset| (offset, old_string))
                    .chain(matches.take(replacements - saved)),
                new_string,
            )
        };
written?;Ok((replacements,bytes_written))}
fn replace_all_shrink(content: String, needle: &str, replacement: &str) -> (Vec<u8>, usize) {
    debug_assert!(needle.len() > 1 && replacement.len() < needle.len());
    let mut bytes = content.into_bytes();
    let needle = needle.as_bytes();
    let replacement = replacement.as_bytes();
    let finder = Finder::new(needle);
    let mut read = 0;
    let mut written = 0;
    let mut total = 0;
    let mut offsets = [0usize; 256];
    loop {
        let base = read;
        let mut found = finder.find_iter(&bytes[base..]);
        let count = offsets
            .iter_mut()
            .zip(&mut found)
            .map(|(slot, at)| *slot = at)
            .count();
        if count == 0 {
            break;
        }
        let mut i = 0;
        while i < count {
            let at = base + offsets[i];
            let mut end = i + 1;
            while end < count && offsets[end] == offsets[end - 1] + needle.len() {
                end += 1;
            }
            let mut repetitions = end - i;
            if i == 0 && end == offsets.len() {
                // The whole batch is one exact repeated original block.
                // Follow it by comparing original blocks before mutating,
                // then count only the short tail of that run.
                let block_len = needle.len() * repetitions;
                let mut scan = at + block_len;
                while bytes[scan..].starts_with(&bytes[at..at + block_len]) {
                    scan += block_len;
                    repetitions += offsets.len();
                }
                repetitions += bytes[scan..]
                    .chunks_exact(needle.len())
                    .take_while(|part| *part == needle)
                    .count();
            }

            let unchanged = at - read;
            if read != written && unchanged != 0 {
                bytes.copy_within(read..at, written);
            }
            written += unchanged;
            let length = replacement.len() * repetitions;
            if replacement.len() == 1 {
                bytes[written..written + length].fill(replacement[0]);
            } else if length != 0 {
                bytes[written..written + replacement.len()].copy_from_slice(replacement);
                // Copy the already written replacement prefix to expand
                // adjacent matches in bulk; all these destinations are
                // still within the source span we just proved.
                let mut filled = replacement.len();
                while filled < length {
                    let next = filled.min(length - filled);
                    bytes.copy_within(written..written + next, written + filled);
                    filled += next;
                }
            }
            written += length;
            read = at + needle.len() * repetitions;
            total += repetitions;
            i = end;
        }
        if count < offsets.len() {
            break;
        }
    }
    if read != written {
        bytes.copy_within(read.., written);
        bytes.truncate(written + bytes.len() - read);
    }
    (bytes, total)
}

fn new(content:String,old:&str,new:&str,mut target:impl Write)->io::Result<(usize,usize)>{
 let (bytes,count)=replace_all_shrink(content,old,new);if count==0{return Ok((0,0));} target.write_all(&bytes)?; Ok((count,bytes.len()))
}
struct Count(usize);
impl Write for Count {fn write(&mut self,b:&[u8])->io::Result<usize>{black_box(b);self.0+=b.len();Ok(b.len())} fn flush(&mut self)->io::Result<()> {Ok(())}}
fn main(){
 let args:Vec<_>=std::env::args().collect();
 if args[1]=="test" {let mut cases=0;
 for n in [0,1,2,30,31,32,33,63,64,255,256,257,4096,65536]{
  for (needle,rep) in [("aa",""),("aa","a"),("aaa","ab"),("whatever","12"),("🦀","é"),("стар","新"),("aé","a"),("old anchor","new")]{
   if needle.len()<=rep.len(){continue}
   for gap in ["","x","🦀","prefix trailing text
"]{
     let text=format!("{gap}{}{}",format!("{needle}{gap}").repeat(n),needle);
     let mut a=Vec::new();let mut b=Vec::new();
     assert_eq!(old(text.clone(),needle,rep,&mut a).unwrap(),new(text.clone(),needle,rep,&mut b).unwrap());
     assert_eq!(a,b);assert_eq!(a,text.replace(needle,rep).as_bytes());cases+=1;
   }
  }
 }
 println!("parity={cases}");return;
 }
 let m=&args[1];let variant=&args[2]; let n:usize=args[3].parse().unwrap();
 let (text,needle,rep)=match m.as_str(){
 "small" => ("fn old anchor() {}\n".repeat(40),"old anchor","new"),
 "small_sparse" => (format!("{}aa{}", "line\n".repeat(250),"β".repeat(80)),"aa","b"),
 "densemulti" => ("fn old anchor() {}\n".repeat(95000),"old anchor","new"),
 "shortdense" => ("aaaaa".repeat(350000),"aa","b"),
 "delete" => ("aaaaa".repeat(350000),"aa",""),
 "utf8dense" => ("стар -> α;\n".repeat(100000),"стар","新"),
 "sparsewide" => (format!("{}old anchor{}old anchor", "z".repeat(900000),"β".repeat(450000)),"old anchor","new"),
 "sparse_short" => (format!("{}aa{}aa","z".repeat(900000),"β".repeat(450000)),"aa","b"),
 "absent" => ("z".repeat(1800000),"old anchor","new"),
 _=>panic!()
 };
 let go=||match variant.as_str(){"old"=>old(text.clone(),needle,rep,Count(0)).unwrap(),"new"=>new(text.clone(),needle,rep,Count(0)).unwrap(),_=>panic!()};
 if args.get(4).is_some_and(|x|x=="memory"){
 black_box(go());let m=std::fs::read_to_string("/proc/self/status").unwrap();let p=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
 println!("{} {} {} {}",args[1],variant,m.lines().find(|x|x.starts_with("VmHWM:")).unwrap(),p.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap());return;
 }for _ in 0..10{black_box(go());}
 let ticks=||{let s=std::fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()};let before=ticks();let t=Instant::now();for _ in 0..n{black_box(go());}let elapsed=ticks()-before;
 println!("{m} {variant} {:.3} {:.4}", t.elapsed().as_nanos() as f64/n as f64/1000.0,elapsed as f64*10000.0/n as f64)
}
