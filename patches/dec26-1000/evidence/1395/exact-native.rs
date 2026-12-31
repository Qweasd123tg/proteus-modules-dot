fn native_text(text: &TextSource) -> SharedString {
    match text {
        TextSource::Owned(text) => SharedString::from(text.as_str()),
        TextSource::Shared(text) => SharedString::from(Arc::clone(text)),
    }
}

