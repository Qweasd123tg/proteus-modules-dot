    fn matches_renderer(&self, language: &str, renderer: Option<&str>) -> bool {
        renderer == Some(self.extension.as_ref()) && self.content.language == language
    }
    fn set_layout_parent(&self, parent: Option<&crate::ui::layout_readiness::Token>) {
        if let Some(parent) = parent {
            let linked = self.layout_ready.set_parent(parent);
            debug_assert!(linked, "content layout dependencies must be acyclic");
        }
    }
    fn reuse_child(
        entity: &Entity<Self>,
        language: &str,
        source: &str,
        renderer: Option<&str>,
        parent: Option<&crate::ui::layout_readiness::Token>,
        routes: &Routes,
        placement: Placement,
        cx: &mut App,
    ) -> bool {
        let view = entity.read_observed(cx);
        if !view.matches_renderer(language, renderer) {
            return false;
        }
        view.set_layout_parent(parent);
        let context = routes.context(placement, Some(view), cx);
        if let Some(next) = updated_content(&view.content, language, source, context, Arc::clone) {
            entity.update(cx, |view, cx| view.update_payload(Some(next), cx));
        }
        true
    }
