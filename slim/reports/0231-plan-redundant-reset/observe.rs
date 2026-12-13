// Stand only: append after main.rs and change only the disposable run argument to Watch.
struct Watch {
    value: Plan,
    id: usize,
    touches: usize,
}
impl Default for Watch {
    fn default() -> Self {
        use std::sync::atomic::{AtomicUsize, Ordering};
        static NEXT: AtomicUsize = AtomicUsize::new(1);
        Self {
            value: Plan::default(),
            id: NEXT.fetch_add(1, Ordering::Relaxed),
            touches: 0,
        }
    }
}
impl Watch {
    fn mark(&mut self, host: &Host, name: &str) {
        eprintln!(
            "LIFE {}",
            serde_json::json!([
                self.id,
                self.touches,
                name,
                host.session,
                host.entries,
                self.value.compacted_entries
            ])
        );
        self.touches += 1;
    }
}
impl Extension for Watch {
    fn project_session_state() -> Option<fn(&mut Value)> {
        Plan::project_session_state()
    }
    fn session_changed(&mut self, host: &mut Host) {
        assert_eq!(self.touches, 0);
        assert!(self.value.compacted_entries.is_none());
        self.mark(host, "fresh");
        self.value.session_changed(host);
    }
    fn render(&mut self, h: &mut Host, v: &str, s: Surface, a: Option<&str>) -> Result {
        self.mark(h, "render");
        self.value.render(h, v, s, a)
    }
    fn closed(&mut self, h: &mut Host, v: &str) {
        self.mark(h, "closed");
        self.value.closed(h, v)
    }
    fn event(&mut self, h: &mut Host, e: &str) {
        self.mark(h, "event");
        self.value.event(h, e)
    }
    fn action(&mut self, h: &mut Host, v: &str, a: &str, x: &Value) -> Result {
        self.mark(h, "action");
        self.value.action(h, v, a, x)
    }
}
