/// Check the exact encoded size without allocating another JSON payload.
pub(crate) fn validate_package_preferences(values: &Map<String, Value>) -> Result<()> {
    serde_json::to_writer(PreferenceBytes(0), values)?;
    Ok(())
}

struct PreferenceBytes(usize);

impl std::io::Write for PreferenceBytes {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > 64 * 1024 - self.0 {
            return Err(std::io::Error::other(
                "visual preference map exceeds 64 KiB",
            ));
        }
        self.0 += bytes.len();
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

