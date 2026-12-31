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
            // Do not use Interrupted: write_all would retry cancellation.
            Err(io::Error::other("edit_file stopped"))
        } else {
            Ok(())
        }
    }
}

impl<W: Write, F: FnMut() -> Result<bool, ProcessModuleError>> Write for CheckedEditWriter<W, F> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.stop.is_some() || self.remaining == 0 {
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

fn stopped_edit(id: &str, name: &str, stop: EditStop) -> Result<String, ProcessModuleError> {
    match stop {
        EditStop::Canceled => err_result(id, name, "edit_file canceled".to_owned()),
        EditStop::Host(error) => Err(error),
    }
}

fn finish_edit(
    id: &str,
    name: &str,
    target_path: &Path,
    mut target: CheckedEditWriter<
        WorkspaceAtomicFile,
        impl FnMut() -> Result<bool, ProcessModuleError>,
    >,
    written: io::Result<()>,
    replacements: usize,
    bytes_written: usize,
) -> Result<String, ProcessModuleError> {
    if let Some(stop) = target.stop.take() {
        return stopped_edit(id, name, stop);
    }
    if let Err(e) = written {
        return err_result(
            id,
            name,
            format!("failed to write {}: {e}", target_path.display()),
        );
    }
    // An abandoned stage is removed by WorkspaceAtomicFile::drop. This
    // check is before publication, not a promise to undo a started commit.
    if target.check_stop().is_err() {
        return stopped_edit(id, name, target.stop.take().expect("stopped edit"));
    }
    if let Err(error) = target.inner.commit() {
        return err_result(id, name, error);
    }

    let metadata = json!({
        "path": target_path.display().to_string(),
        "replacements": replacements,
        "bytes_written": bytes_written,
    });
    ok_result(
        id,
        name,
        format!(
            "Replaced {replacements} occurrence(s) in {}",
            target_path.display()
        ),
        metadata,
    )
}
