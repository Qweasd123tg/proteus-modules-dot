pub(super) struct Plain {
    source: SharedString,
    // The full endpoint always uses the same limits; count its hidden tail
    // once for this source, not on every open or animating redraw.
    remaining_lines: OnceCell<usize>,
    // The width cache already owns the presented text while it is mounted.
    // Keep only a weak pointer to its outer owner, not to the string's
    // allocation, so an offscreen fence cannot retain another preview.
    expanded_preview: RefCell<Weak<SharedString>>,
    open: bool,
}

impl Plain {
    pub(super) fn new(source: &str) -> Self {
        Self {
            source: SharedString::from(source),
            remaining_lines: OnceCell::new(),
            expanded_preview: RefCell::new(Weak::new()),
            open: false,
        }
    }

    pub(super) fn set_source(&mut self, source: &str) {
        if self.source.as_ref() != source {
            self.source = SharedString::from(source);
            self.remaining_lines.take();
            *self.expanded_preview.get_mut() = Weak::new();
        }
    }


    fn preview(&self) -> SharedString {
        let (prefix, _) = bounded_prefix(&self.source, PEEK_LINES, PEEK_BYTES);
        let prefix=prefix.trim_end();
        if prefix.len()==self.source.len(){self.source.clone()} else{SharedString::from(prefix)}
    }
    fn copy(&self)->SharedString{self.source.clone()}
}
