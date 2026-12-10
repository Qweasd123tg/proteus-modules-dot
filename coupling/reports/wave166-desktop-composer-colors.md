# Desktop: snapshot three composer colours, not the entire theme

Desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`; deduplication through Dot `7062d247a1e440b81baaac73bd2a8c5e2ee8512e`. #0693 changed the inner activity strip and question card. This patch covers the separate outer composer, including when the dock is absent; it does not change any of the child components or extension slots.

The composer copied the complete GPUI theme on every construction before invoking its mutable child callbacks. It only used that snapshot for the optional saved-history caption, the optional activity dock, and the writing surface. It now captures those three colours at the original point, using the same shared kit functions. A callback changing the active theme mid-render therefore does not silently recolour those three surfaces. Live frame borders continue to consult the live theme just as before. No cache or new widget abstraction.

**Tradeoff:** the dock fill is now computed even when the dock is absent (one opacity adjustment and blend). In exchange, the outer composer no longer clones or drops a Theme. Do not interpret this as a measured RAM or frame-time reduction.

**Evidence (Rust 1.100.1).** An isolated native fixture ran both versions of the pinned composer method across **8,224** theme/state scenarios, on stock and on the stacked caption variant: 257 palettes, dock/caption/banner/extension-control combinations, and callback-time theme changes on/off. Both element trees, colours/opacity, and the order of the five child callbacks matched for every pair. This used the original kit colour helpers and upstream GPUI colour-conversion/compositing method bodies with inert layout and context sinks. The complete composer methods for both variants also typechecked against genuine GPUI Entity/Context/element APIs with the adjacent app-specific children stubbed (Rust metadata). No Desktop window, compositor or FPS run.

In a separate release-codegen probe with the actual GPUI `Theme` and `Hsla` types, a Theme is **15,336 bytes** on this target; three colour values are **48 bytes**. The pre-change capture compiled to multiple memcpy calls and reference-count management. The post-change capture has no memcpy or Theme clone/drop; it calls the normal opacity/blend. These are local type sizes and generated operations, not memory accounting for the app.

**One patch, two application contexts** (use only one).
- Standalone / after #0698: `desktop-capture-composer-colours-before-child-render.patch`, SHA256 `e27e2f0f4e92bdc3a23ef937d94c5869a1fc9a33966dc13e17555f83b3cc6794`.
- When #0683's saved-history caption is already applied: `after-0683.patch`, SHA256 `04f5de972179efac3ed4b5bd26471dff6c31c11274f91028c29aea314a0ad558`. Same code change; neighbouring caption text differs. Verified cached whitespace-error check **and actual apply** on the exact base, after #0698, after #0683, and after #0683 + #0698 on separate indexes. No upstream or Dot writes.
