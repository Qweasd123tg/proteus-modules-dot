use gpui::{App, WeakEntity};
use gpui_base::text::TextViewState;
use std::cell::Cell;

#[derive(Default)]
struct ReadyTree {
    ready: Cell<bool>,
    pending: Cell<Option<WeakEntity<TextViewState>>>,
}

impl ReadyTree {
    fn reset(&mut self) {
        self.ready.set(false);
        self.pending.take();
    }

    fn observed(&self, ready: impl FnOnce() -> bool) {
        if self.ready.get() && !ready() {
            self.ready.set(false);
        }
    }

    #[inline]
    fn blocked(&self, cx: &App) -> bool {
        let Some(pending) = self.pending.take() else {
            return false;
        };
        if pending.upgrade().is_some_and(|state| !state.read(cx).is_ready()) {
            self.pending.set(Some(pending));
            // Recheck a live witness, not a previously cached negative.
            return true;
        }
        false
    }

    #[inline]
    fn remember(&self, pending: WeakEntity<TextViewState>) {
        self.pending.set(Some(pending));
    }
}
