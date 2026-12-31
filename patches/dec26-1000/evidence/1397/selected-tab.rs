impl DeclarativeView{
    fn selected_tab(&self, path: &str, count: usize) -> usize {
        self.tabs
            .get(path)
            .copied()
            .unwrap_or(0)
            .min(count.saturating_sub(1))
    }

}
