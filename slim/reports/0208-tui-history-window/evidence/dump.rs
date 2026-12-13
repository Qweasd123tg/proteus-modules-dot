#[cfg(test)]
impl Children {
    pub(crate) fn arch19_dump(&self) -> String {
        let mut titles = self
            .0
            .lock()
            .unwrap()
            .values()
            .map(|v| v.title.clone())
            .collect::<Vec<_>>();
        titles.sort();
        titles.join("~")
    }
}
