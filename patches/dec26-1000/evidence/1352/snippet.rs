// The earlier path metadata check keeps its existing fast diagnostic, but
// it is not evidence of the actual byte count after opening or a concurrent
// extension. Never stage an edit based on more than the declared input limit.
fn read_edit_content(path: &Path) -> io::Result<String> {
    let file = File::open(path)?;
    // Like fs::read_to_string, use fresh descriptor metadata only as a
    // reservation hint. Include the overflow probe for exact-cap files.
    let hint = file.metadata().map_or(0, |metadata| metadata.len());
    read_bounded_edit(file, hint)
}

fn read_bounded_edit(reader: impl Read, size_hint: u64) -> io::Result<String> {
    let mut bytes = Vec::new();
    bytes.try_reserve_exact(size_hint.min(MAX_EDIT_FILE_BYTES) as usize + 1)?;
    reader
        .take(MAX_EDIT_FILE_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_EDIT_FILE_BYTES {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "file grew beyond the 2 MiB edit budget",
        ));
    }
    // Match fs::read_to_string's invalid UTF-8 diagnostic for ordinary input.
    String::from_utf8(bytes).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            "stream did not contain valid UTF-8",
        )
    })
}

#[cfg(test)]
#[test]
fn edit_reads_the_actual_limit_after_metadata_grows_stale() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("growing.txt");
    let file = File::create(&path).unwrap();
    file.set_len(MAX_EDIT_FILE_BYTES - 1).unwrap();
    let admitted = std::fs::metadata(&path).unwrap().len();
    assert!(admitted <= MAX_EDIT_FILE_BYTES);
    // Deterministic substitute for a writer racing the earlier stat.
    file.set_len(64 * 1024 * 1024).unwrap();
    let error = read_edit_content(&path).unwrap_err();
    assert_eq!(error.to_string(), "file grew beyond the 2 MiB edit budget");
    assert_eq!(std::fs::metadata(&path).unwrap().len(), 64 * 1024 * 1024);
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 1);

    struct CountingReader {
        remaining: u64,
        read: u64,
    }
    impl Read for CountingReader {
        fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
            let count = self.remaining.min(bytes.len() as u64) as usize;
            bytes[..count].fill(b'x');
            self.remaining -= count as u64;
            self.read += count as u64;
            Ok(count)
        }
    }
    let mut reader = CountingReader {
        remaining: 64 * 1024 * 1024,
        read: 0,
    };
    let error = read_bounded_edit(&mut reader, admitted).unwrap_err();
    assert_eq!(error.to_string(), "file grew beyond the 2 MiB edit budget");
    assert_eq!(reader.read, MAX_EDIT_FILE_BYTES + 1);
}

#[cfg(test)]
#[test]
fn bounded_edit_keeps_existing_utf8_io_and_exact_size_results() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("input.txt");
    for bytes in [
        Vec::new(),
        b"small\r\ntext\n".to_vec(),
        "я🦀終".repeat(100).into_bytes(),
        vec![b'a'; MAX_EDIT_FILE_BYTES as usize - 1],
        vec![b'x'; MAX_EDIT_FILE_BYTES as usize],
        b"valid\xff".to_vec(),
        b"valid\xf0\x9f".to_vec(),
    ] {
        std::fs::write(&path, &bytes).unwrap();
        let expected = std::fs::read_to_string(&path).map_err(|e| (e.kind(), e.to_string()));
        let observed = read_edit_content(&path).map_err(|e| (e.kind(), e.to_string()));
        assert_eq!(observed, expected);
    }
    std::fs::remove_file(&path).unwrap();
    let expected = std::fs::read_to_string(&path).unwrap_err();
    let observed = read_edit_content(&path).unwrap_err();
    assert_eq!(
        (observed.kind(), observed.to_string()),
        (expected.kind(), expected.to_string())
    );
    let expected = std::fs::read_to_string(dir.path()).unwrap_err();
    let observed = read_edit_content(dir.path()).unwrap_err();
    assert_eq!(
        (observed.kind(), observed.to_string()),
        (expected.kind(), expected.to_string())
    );

    // Read errors still precede decoding errors for ordinary partial input.
    struct BrokenAfterInvalid(bool);
    impl Read for BrokenAfterInvalid {
        fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
            if self.0 {
                return Err(io::Error::other("fixture read failed"));
            }
            self.0 = true;
            output[0] = 0xff;
            Ok(1)
        }
    }
    let error = read_bounded_edit(BrokenAfterInvalid(false), 0).unwrap_err();
    assert_eq!(error.to_string(), "fixture read failed");

    // The real cap takes precedence over UTF-8 only on an oversized read.
    let mut oversized = vec![b'a'; MAX_EDIT_FILE_BYTES as usize + 1];
    oversized[0] = 0xff;
    std::fs::write(&path, &oversized).unwrap();
    assert_eq!(
        read_edit_content(&path).unwrap_err().to_string(),
        "file grew beyond the 2 MiB edit budget",
    );
}
