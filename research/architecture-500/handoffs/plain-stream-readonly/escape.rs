//! Copy literal runs once; each destination escapes only its required bytes.

pub(super) const TEXT: u8 = 0;
pub(super) const ATTRIBUTE: u8 = 1;
pub(super) const REFERENCE: u8 = 2;

pub(super) fn push<const POLICY: u8>(source: &str, output: &mut String, ending: &str) {
    if (POLICY == TEXT || POLICY == ATTRIBUTE) && source.len() >= 4096 {
        return push_blocks::<POLICY>(source, output, ending);
    }
    let mut start = 0;
    for (index, byte) in source.bytes().enumerate() {
        let replacement = match byte {
            b'&' => "&amp;",
            b'<' => "&lt;",
            b'>' => "&gt;",
            b'"' if POLICY != TEXT => "&quot;",
            b'\\' if POLICY == REFERENCE => "&#92;",
            b'\n' if POLICY == REFERENCE => "&#10;",
            b'\r' if POLICY == REFERENCE => "&#13;",
            b'\t' if POLICY == REFERENCE => "&#9;",
            _ => continue,
        };
        // Matched ASCII bytes cannot be inside a UTF-8 code point.
        if start < index {
            output.push_str(&source[start..index]);
        }
        output.push_str(replacement);
        start = index + 1;
    }
    let tail = &source[start..];
    if !ending.is_empty() {
        // Reserve final literal bytes and closing tag together.
        output.reserve_exact(tail.len() + ending.len());
    }
    output.push_str(tail);
    output.push_str(ending);
}

// Keep the ordinary short/dense attribute and reference paths independent
// of the large text/attribute scanner.
#[inline(never)]
fn push_blocks<const POLICY: u8>(source: &str, output: &mut String, ending: &str) {
    let mut start = 0;
    let mut emit = |index: usize, byte| {
        let replacement = match byte {
            b'&' => "&amp;",
            b'<' => "&lt;",
            b'>' => "&gt;",
            b'"' if POLICY == ATTRIBUTE => "&quot;",
            _ => return,
        };
        if start < index {
            output.push_str(&source[start..index]);
        }
        output.push_str(replacement);
        start = index + 1;
    };
    let bytes = source.as_bytes();
    let (words, remainder) = bytes.as_chunks::<8>();
    for (word_index, word) in words.iter().enumerate() {
        let value = u64::from_le_bytes(*word);
        let mut mask = byte_mask::<b'&'>(value) | byte_mask::<b'<'>(value) | byte_mask::<b'>'>(value);
        if POLICY == ATTRIBUTE {
            mask |= byte_mask::<b'"'>(value);
        }
        while mask != 0 {
            let offset = mask.trailing_zeros() as usize / 8;
            emit(word_index * 8 + offset, word[offset]);
            mask &= mask - 1;
        }
    }
    for (offset, byte) in remainder.iter().copied().enumerate() {
        emit(words.len() * 8 + offset, byte);
    }
    let tail = &source[start..];
    if !ending.is_empty() {
        output.reserve_exact(tail.len() + ending.len());
    }
    output.push_str(tail);
    output.push_str(ending);
}

#[inline]
// Each low-7-bit lane plus LOW is at most 254, so no carry crosses
// lanes. The high bit stays set precisely for a matching byte.
pub(super) fn byte_mask<const BYTE: u8>(word: u64) -> u64 {
    let word = word ^ u64::from_le_bytes([BYTE; 8]);
    const LOW: u64 = 0x7f7f_7f7f_7f7f_7f7f;
    !(((word & LOW) + LOW) | word | LOW)
}

/// Prove literal Markdown text and count its HTML escape expansion.
pub(super) fn literal_expansion(source: &str) -> Option<usize> {
    if !source.starts_with(char::is_alphabetic) || source.ends_with(char::is_whitespace) {
        return None;
    }
    literal_expansion_from::<false>(source, 0)
}

#[cfg(test)]
fn literal_root(source: &str) -> bool {
    source.starts_with(char::is_alphabetic)
        && !source.ends_with(char::is_whitespace)
        && literal_expansion_from::<true>(source, 0).is_some()
}

/// The old bytes were already proved as one unescaped paragraph. Only a
/// trailing slash can change its own classification at the append seam;
/// a new dot still inspects the original preceding bytes for "www.".
pub(super) fn literal_append(source: &str, from: usize) -> bool {
    !source.ends_with(char::is_whitespace)
        && literal_expansion_from::<true>(source, from.saturating_sub(1)).is_some()
}

#[inline]
fn literal_expansion_from<const VERBATIM_ROOT: bool>(source: &str, start: usize) -> Option<usize> {
    let bytes = source.as_bytes();
    let mut extra = 0;
    let literal = bytes
        .iter()
        .enumerate()
        .skip(start)
        .all(|(i, &byte)| match byte {
            // GFM also links bare www. names, including mixed case.
            b'.' => i < 3 || !bytes[i - 3..i].eq_ignore_ascii_case(b"www"),
            // File paths are literal; keep protocol and double-slash names
            // on the GFM path, where the parser owns their interpretation.
            b'/' => bytes.get(i + 1) != Some(&b'/'),
            b'\r' | b'\n' | b'&' | b'<' | b'>' if VERBATIM_ROOT => false,
            // Keep physical line endings exactly; markdown-rs does not normalize
            // soft wraps, including a mixture of CR, LF and CRLF.
            b'\n' if i > 0 && bytes[i - 1] == b'\r' => true,
            b'\r' | b'\n' => {
                let next = i + 1 + usize::from(byte == b'\r' && bytes.get(i + 1) == Some(&b'\n'));
                !source[..i].ends_with(char::is_whitespace)
                    && source[next..].starts_with(char::is_alphabetic)
            }
            b' ' | b',' | b'!' | b'?' | b':' | b';' | b'-' | b'(' | b')' => true,
            // Inside an already proved paragraph, these punctuation bytes
            // need only HTML escaping. An entity or a raw tag still defers
            // to GFM, as do possible links and block openers above.
            b'&' if bytes
                .get(i + 1)
                .is_none_or(|next| !next.is_ascii_alphabetic() && *next != b'#') =>
            {
                extra += 4;
                true
            }
            b'<' if bytes
                .get(i + 1)
                .is_none_or(|next| next.is_ascii_whitespace() || next.is_ascii_digit()) =>
            {
                extra += 3;
                true
            }
            b'>' => {
                extra += 3;
                true
            }
            _ => !byte.is_ascii() || byte.is_ascii_alphanumeric(),
        });
    literal.then_some(extra)
}

#[cfg(test)]
#[test]
fn each_destination_escapes_only_its_own_markup_with_literal_unicode() {
    let source = "Ж🧭&<>\"\\\n\r\t";
    let mut text = "prefix ".to_owned();
    let mut attribute = text.clone();
    let mut reference = text.clone();
    push::<TEXT>(source, &mut text, "</span>");
    push::<ATTRIBUTE>(source, &mut attribute, "</div>");
    push::<REFERENCE>(source, &mut reference, "");
    assert_eq!(text, "prefix Ж🧭&amp;&lt;&gt;\"\\\n\r\t</span>");
    assert_eq!(attribute, "prefix Ж🧭&amp;&lt;&gt;&quot;\\\n\r\t</div>");
    assert_eq!(
        reference,
        "prefix Ж🧭&amp;&lt;&gt;&quot;&#92;&#10;&#13;&#9;"
    );
}

#[cfg(test)]
#[test]
fn verbatim_root_proof_and_append_agree_with_a_fresh_literal_proof() {
    for head in [
        "Alpha",
        "Information ends /",
        "Now WWW",
        "Résumé 😀",
        "Итог здесь",
        "Use http:",
    ] {
        assert!(literal_root(head));
        for tail in [
            " complete",
            "word.",
            "/",
            "//file",
            ".example",
            " & text",
            "\nA soft wrap",
            "\r\nNext line",
            " > 1",
            " $x$",
            " final ",
            "следующий",
            " more **styled**",
        ] {
            let source = format!("{head}{tail}");
            assert_eq!(
                literal_append(&source, head.len()),
                literal_root(&source),
                "{source:?}"
            );
        }
    }
}

#[cfg(test)]
#[test]
fn text_blocks_match_every_byte_lane_and_unicode_boundary() {
    for byte in 0..=255u8 {
        for offset in 0..8 {
            let mut source = [b'x'; 8];
            source[offset] = byte;
            let word = u64::from_le_bytes(source);
            for (wanted, mask) in [
                (b'&', byte_mask::<b'&'>(word)),
                (b'<', byte_mask::<b'<'>(word)),
                (b'>', byte_mask::<b'>'>(word)),
            ] {
                assert_eq!(mask, if byte == wanted { 0x80u64 << (8 * offset) } else { 0 });
            }
        }
    }
    let alphabet = ["a", "&", "<", ">", "Ж", "漢", "🧭", "q", " ", "_"];
    let mut seed = 0x26dd_9ab6u64;
    for prefix in [0, 1, 7, 8, 4095, 4096, 4097] {
        let mut source = "x".repeat(prefix);
        for _ in 0..4096 {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            source.push_str(alphabet[(seed >> 32) as usize % alphabet.len()]);
        }
        let mut expected = "prefix ".to_owned();
        for character in source.chars() {
            match character {
                '&' => expected.push_str("&amp;"),
                '<' => expected.push_str("&lt;"),
                '>' => expected.push_str("&gt;"),
                _ => expected.push(character),
            }
        }
        expected.push_str("</span>");
        let mut actual = "prefix ".to_owned();
        push::<TEXT>(&source, &mut actual, "</span>");
        assert_eq!(actual, expected);
    }
}
