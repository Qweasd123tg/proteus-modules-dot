# 0270-desktop-parameter-schema

[Patch](../../ready/0270-desktop-reuse-parameter-schema-for-editor-mode.patch).

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. Production +52/−52. Share the editable-fields decision and reuse an already-resolved parameter schema for editor preparation, JSON/form controls and disclosure. No provider-form or editability guard change. Keep absent schema distinct from empty schema, and avoid a second lookup or counting beyond two editable fields for the single-field case.

Fourteen exact hunks on three blobs. Native Rust 1.100.1 on actual decision paths with synthetic widgets: five existing extracted checks and an A/B of 11,760 loaded states plus six without a loaded profile. Compared JSON/form mode, section visibility, inline presentation and absence messages. Counted fewer lookups in selected paths; did not run live GPUI or benchmark app speed.
