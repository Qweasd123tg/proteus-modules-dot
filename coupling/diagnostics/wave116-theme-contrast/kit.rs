use gpui_kit::component::ThemeColor;
use gpui_kit::Hsla;
pub(crate) fn composer_background(theme: &ThemeColor) -> Hsla {
    theme.secondary
}

/// The attached controls form an intermediate layer between chat and input.
/// Share the same theme colors across palettes without adding another token.
pub(crate) fn composer_dock_background(theme: &ThemeColor) -> Hsla {
    theme.background.blend(theme.secondary.opacity(1. / 3.))
}

