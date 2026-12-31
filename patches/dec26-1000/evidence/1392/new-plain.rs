#[derive(Clone)]
enum PlainSource {
    Short(SharedString),
    Long(Arc<String>),
}
impl PlainSource {
    fn new(source: &Arc<String>) -> Self {
        if source.len() <= PEEK_BYTES {
            Self::Short(SharedString::from(source.as_str()))
        } else {
            Self::Long(Arc::clone(source))
        }
    }
    fn as_str(&self) -> &str {
        match self {
            Self::Short(source) => source.as_str(),
            Self::Long(source) => source.as_str(),
        }
    }
    fn copy(&self) -> SharedString {
        match self {
            Self::Short(source) => source.clone(),
            Self::Long(source) => SharedString::from(source.as_str()),
        }
    }
    fn adopt(&mut self, source: &Arc<String>) -> bool {
        if matches!(self, Self::Long(current) if Arc::ptr_eq(current, source)) {
            return false;
        }
        let changed = self.as_str() != source.as_str();
        if changed || matches!(self, Self::Long(_)) {
            *self = Self::new(source);
        }
        changed
    }
}
struct Plain {
    source: PlainSource,
    remaining_lines: OnceCell<usize>,
    expanded_preview: RefCell<Weak<SharedString>>,
    open: bool,
}
impl Plain {
    fn new(source: &Arc<String>) -> Self {
        Self {
            source: PlainSource::new(source),
            remaining_lines: OnceCell::new(),
            expanded_preview: RefCell::new(Weak::new()),
            open: false,
        }
    }
    fn set_source(&mut self, source: &Arc<String>) {
        if self.source.adopt(source) {
            self.remaining_lines.take();
            *self.expanded_preview.get_mut() = Weak::new();
        }
    }
    fn preview(&self) -> SharedString {
        let text=self.source.as_str();
        let (prefix, _) = bounded_prefix(text, PEEK_LINES, PEEK_BYTES);
        let prefix=prefix.trim_end();
        if prefix.len()==text.len(){self.source.copy()}else{SharedString::from(prefix)}
    }
    fn copy(&self)->SharedString{self.source.copy()}
}
