fn updated_content<C: AsRef<serde_json::Value>>(
    current: &Content,
    language: &str,
    source: impl AsRef<str> + Into<Arc<str>>,
    context: C,
    own: impl FnOnce(C) -> Arc<serde_json::Value>,
) -> Option<Arc<Content>> {
    let retained = std::ptr::eq(current.context.as_ref(), context.as_ref());
    let same_source = current.language == language && {
        let previous = current.source.as_ref();
        let next = source.as_ref();
        std::ptr::eq(previous, next) || previous == next
    };
    if same_source && (retained || current.context.as_ref() == context.as_ref()) {
        return None;
    }
    Some(Arc::new(Content {
        language: language.into(),
        // Nested renderers supply a borrowed source. A route-only update
        // must advance its revision without copying that unchanged body.
        source: if same_source {
            Arc::clone(&current.source)
        } else {
            source.into()
        },
        context: if retained {
            Arc::clone(&current.context)
        } else {
            own(context)
        },
        source_revision: Some(current.source_revision.unwrap_or_default().wrapping_add(1)),
    }))
}
