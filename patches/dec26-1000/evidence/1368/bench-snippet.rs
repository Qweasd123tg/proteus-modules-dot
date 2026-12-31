const EDIT_CANCEL_INTERVAL: usize = 64 * 1024;

enum EditStop {
    Canceled,
    Host(ProcessModuleError),
}

struct CheckedEditWriter<W, F> {
    inner: W,
    is_cancelled: F,
    remaining: usize,
    stop: Option<EditStop>,
}

impl<W, F: FnMut() -> Result<bool, ProcessModuleError>> CheckedEditWriter<W, F> {
    fn new(inner: W, is_cancelled: F) -> Self {
        Self {
            inner,
            is_cancelled,
            remaining: EDIT_CANCEL_INTERVAL,
            stop: None,
        }
    }

    fn check_stop(&mut self) -> io::Result<()> {
        if self.stop.is_none() {
            self.stop = match (self.is_cancelled)() {
                Ok(false) => None,
                Ok(true) => Some(EditStop::Canceled),
                Err(error) => Some(EditStop::Host(error)),
            };
        }
        if self.stop.is_some() {
            // Latch at the next write boundary, including BufWriter drop.
            self.remaining = 0;
            // Do not use Interrupted: write_all would retry cancellation.
            Err(io::Error::other("edit_file stopped"))
        } else {
            Ok(())
        }
    }
}

impl<W: Write, F: FnMut() -> Result<bool, ProcessModuleError>> Write for CheckedEditWriter<W, F> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.remaining == 0 {
            self.check_stop()?;
            self.remaining = EDIT_CANCEL_INTERVAL;
        }
        let limit = bytes.len().min(self.remaining);
        let written = self.inner.write(&bytes[..limit])?;
        self.remaining -= written;
        Ok(written)
    }

    fn flush(&mut self) -> io::Result<()> {
        if self.stop.is_some() {
            self.check_stop()?;
        }
        self.inner.flush()
    }
}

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

/// Emit adjacent matches using one bounded repeated-replacement page.
/// All offsets are nonoverlapping one-byte ASCII matches in source order.
fn write_growing_runs(
    target: impl Write,
    content: &str,
    offsets: impl Iterator<Item = usize>,
    replacement: &str,
) -> io::Result<()> {
    let copies = 8192 / replacement.len();
    let page = replacement.repeat(copies);
    let mut out = BufWriter::new(target);
    let mut cursor = 0;
    let mut matches = offsets.peekable();
    let (mut observed, mut groups) = (0, 0);
    while let Some(offset) = matches.next() {
        out.write_all(&content.as_bytes()[cursor..offset])?;
        cursor = offset + 1;
        let mut count = 1;
        while matches.peek() == Some(&cursor) {
            let _ = matches.next();
            cursor += 1;
            count += 1;
        }
        observed += count;
        groups += 1;
        while count >= copies {
            out.write_all(page.as_bytes())?;
            count -= copies;
        }
        out.write_all(&page.as_bytes()[..count * replacement.len()])?;
        if observed >= 4096 {
            // A dense prefix does not guarantee a dense tail. Resume the
            // ordinary span writer if adjacency stops amortizing the runs.
            if groups * 3 > observed {
                for offset in matches {
                    out.write_all(&content.as_bytes()[cursor..offset])?;
                    out.write_all(replacement.as_bytes())?;
                    cursor = offset + 1;
                }
                break;
            }
            observed = 0;
            groups = 0;
        }
    }
    out.write_all(&content.as_bytes()[cursor..])?;
    out.flush()
}
