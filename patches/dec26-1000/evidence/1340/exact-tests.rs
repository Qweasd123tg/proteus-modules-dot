use memchr::memmem::Finder;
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

#[test]
fn shrinking_replace_all_preserves_original_matches_and_owned_buffer() {
    for (needle, replacement) in [
        ("anchorXX", "short"),
        ("запись語🦀", "é"),
        ("aaaa", "aa"),
        ("aa", ""),
        ("aa", "b"),
        ("🦀", "é"),
    ] {
        for count in [0, 1, 31, 32, 33, 255, 256, 257, 511, 512, 513, 1024, 2049] {
            for gap in ["", "x", "α🦀\r\n"] {
                let text = format!(
                    "{gap}{}{gap}{}tail",
                    needle.repeat(count),
                    format!("{needle}{gap}").repeat(count),
                );
                let expected = text.replace(needle, replacement);
                let expected_count = text.matches(needle).count();
                let allocation = text.as_ptr();
                let (actual, actual_count) = replace_all_shrink(text, needle, replacement);
                assert_eq!(actual, expected.as_bytes());
                assert_eq!(actual_count, expected_count);
                assert_eq!(actual.as_ptr(), allocation);
            }
        }
        let text = format!(
            "{}{}{}",
            "x".repeat(768 * 1024),
            format!("{needle} tail\n").repeat(257),
            "x".repeat(768 * 1024),
        );
        let expected = text.replace(needle, replacement);
        let expected_count = text.matches(needle).count();
        let allocation = text.as_ptr();
        let (actual, actual_count) = replace_all_shrink(text, needle, replacement);
        assert_eq!(actual, expected.as_bytes());
        assert_eq!(actual_count, expected_count);
        assert_eq!(actual.as_ptr(), allocation);
    }
}

#[test]
fn randomized_shrinking_nonoverlap() {
 let mut seed=19u64;
 for i in 0..3000{
  let needle=["aa","aba","🦀","яя","abcdefgh","aé"][i%6];let replacement=["","a","β","x"][i%4];
  if replacement.len()>=needle.len(){continue}
  let mut source=String::new();
  for _ in 0..(i%1024){
   seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1);
   source.push_str([needle,"a","🦀","β","x"," "][(seed>>32)as usize%6]);
  }
  let expected=source.replace(needle,replacement);
  let count=source.matches(needle).count();
  let (actual,num)=replace_all_shrink(source,needle,replacement);
  assert_eq!(actual,expected.as_bytes());
  assert_eq!(num,count);
 }
}
