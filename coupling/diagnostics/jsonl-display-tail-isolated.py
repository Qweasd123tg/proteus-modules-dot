from pathlib import Path

base = Path(__file__).parent
support = """use anyhow::{ensure, Result};
use memchr::{memchr, memrchr};
use std::{fs::File, io::{Read, Seek, SeekFrom}, path::Path};
"""
oracle = r'''
fn oracle(input: &[u8]) -> &[u8] {
    let start = input.len().saturating_sub(WINDOW_BYTES as usize);
    let mut begin = 0;
    let mut complete = None;
    for (index, byte) in input.iter().enumerate() {
        if *byte == b'\n' {
            if begin >= start {
                complete = Some(complete.as_ref().map_or(begin, |range: &std::ops::Range<usize>| range.start)..index);
            }
            begin = index + 1;
        }
    }
    match complete {
        Some(selected) => &input[selected],
        None => &[],
    }
}

#[test]
fn selected_bytes_match_complete_line_oracle() {
    let file = tempfile::NamedTempFile::new().unwrap();
    let mut n = 0;
    for prefix in [0, 1, 7, 1000, 524_280, 524_288, 524_289] {
        for fill in [b'\n', 0xF2] {
            for middle in [b"".as_slice(), b"\n", b"one\n\ntwo\n", b"abc\xfe\n"] {
                for suffix in [b"".as_slice(), b"torn", b"\n", b"\r\n"] {
                    let mut input = vec![fill; prefix];
                    input.extend_from_slice(middle);
                    input.extend_from_slice(suffix);
                    std::fs::write(file.path(), &input).unwrap();
                    let (bytes, _) = read_copied_for_oracle(file.path());
                    assert_eq!(bytes, oracle(&input), "prefix={prefix} fill={fill} middle={middle:?} suffix={suffix:?}");
                    n+=1;
                }
            }
        }
    }
    println!("oracle_fixtures={n}");
}

#[test]
fn huge_selected_suffix_copies_from_range_or_borrows_it() {
    let file = tempfile::NamedTempFile::new().unwrap();
    let mut input = vec![b'x'; WINDOW_BYTES as usize];
    input.push(b'\n');
    for _ in 0..511 {
        input.extend(std::iter::repeat_n(b'a', 1023));
        input.push(b'\n');
    }
    input.extend_from_slice(b"torn");
    std::fs::write(file.path(), &input).unwrap();
    let (bytes, selected_offset) = read_copied_for_oracle(file.path());
    assert_eq!(bytes, oracle(&input));
    assert_eq!(bytes.len(), 511 * 1024 - 1);
    println!("complete_bytes={} selected_offset={selected_offset}",bytes.len());
}
'''
for arm in ["before", "after"]:
    x=(base/f"{arm}.rs").read_text()
    win_line=next(line for line in x.splitlines() if line.startswith("const WINDOW_BYTES"))
    fn=x[x.index("fn read_window"):x.index("fn project_tail")]
    tests=x[x.index("#[cfg(test)]\nmod tests {"):]
    shim = {
        "before": """fn read_copied_for_oracle(path: &Path) -> (Vec<u8>, usize) {
            (read_window(path).unwrap(), 0)
        }""",
        "after": """fn read_copied_for_oracle(path: &Path) -> (Vec<u8>, usize) {
            let mut buffer = Vec::new();
            let bytes = read_window(path, &mut buffer).unwrap();
            let ptr = bytes.as_ptr() as usize;
            let result = bytes.to_vec();
            let offset = if result.is_empty() { 0 } else { ptr - buffer.as_ptr() as usize };
            if !result.is_empty() {
                assert_eq!(&buffer[offset..offset + result.len()], result);
            }
            (result, offset)
        }"""
    }[arm]
    (base/f"test-{arm}.rs").write_text(support+win_line+"\n"+fn+tests+shim+"\n"+oracle)
