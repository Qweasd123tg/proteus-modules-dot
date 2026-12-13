impl WorkingCache {
    pub(super) fn arch65_status(&self, view: &str) -> (bool, usize, usize, usize) {
        (
            self.readers.contains(view),
            self.readers.len(),
            self.retention.entries.len(),
            self.retention.bytes,
        )
    }
}
