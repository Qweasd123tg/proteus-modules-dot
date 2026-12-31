#[cfg(test)]
#[test]
fn growing_edit_observes_stop_after_a_bounded_physical_prefix() {
    #[derive(Default)]
    struct CountingWriter {
        bytes: usize,
        maximum: usize,
    }
    impl Write for CountingWriter {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            self.maximum = self.maximum.max(bytes.len());
            let count = bytes.len().min(4096);
            self.bytes += count;
            Ok(count)
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }
    let source = "a".repeat(MAX_EDIT_FILE_BYTES as usize);
    let replacement = "z".repeat(4096);
    let planned = source.len() as u64 * replacement.len() as u64;
    assert_eq!(planned, 8 * 1024 * 1024 * 1024);
    let mut writer = CheckedEditWriter::new(CountingWriter::default(), || Ok(true));
    let error = write_replacements(
        &mut writer,
        &source,
        source.match_indices("a"),
        &replacement,
    )
    .unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::Other);
    assert!(matches!(writer.stop, Some(EditStop::Canceled)));
    assert_eq!(writer.inner.bytes, EDIT_CANCEL_INTERVAL);
    assert!(writer.inner.maximum <= EDIT_CANCEL_INTERVAL);
    assert!(writer.write_all(b"later").is_err());
    assert_eq!(writer.inner.bytes, EDIT_CANCEL_INTERVAL);
}

#[cfg(test)]
#[test]
fn checked_edit_writer_keeps_output_and_bounds_large_physical_writes() {
    #[derive(Default)]
    struct RecordingWriter {
        bytes: Vec<u8>,
        maximum: usize,
    }
    impl Write for RecordingWriter {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            self.maximum = self.maximum.max(bytes.len());
            let count = bytes.len().min(17_003);
            self.bytes.extend_from_slice(&bytes[..count]);
            Ok(count)
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }
    let input = "я🦀
"
    .repeat(40_000);
    let mut probes = 0;
    let mut writer = CheckedEditWriter::new(RecordingWriter::default(), || {
        probes += 1;
        Ok(false)
    });
    writer.write_all(input.as_bytes()).unwrap();
    writer.flush().unwrap();
    writer.check_stop().unwrap();
    assert_eq!(writer.inner.bytes, input.as_bytes());
    assert!(writer.inner.maximum <= EDIT_CANCEL_INTERVAL);
    assert!(writer.stop.is_none());
    drop(writer);
    assert_eq!(probes, (input.len() - 1) / EDIT_CANCEL_INTERVAL + 1);
}
