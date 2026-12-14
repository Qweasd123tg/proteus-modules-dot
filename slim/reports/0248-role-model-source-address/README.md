# 0248: Keep one owner for role-model edits

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0248-core-unify-role-model-source-edits.patch). Production +77/−97 (−20).

Remove the private `RoleModelEdit` copy. Persistence gets the original role address from the baseline and the new selected model from the edited config. Preview and JSON persistence use the same function to resolve and update that address. TOML reuses the existing matching-role iterator without changing first-match versus unique-match rules. Public APIs, preflight decisions, old diagnostics, and the distinction between an absent model and a null value are preserved.

Exactly six source files and 12 hunks round-trip on the pinned Core. A focused native Rust 1.100.1 comparison passed 1,560 cases, three repeats per version, and seven existing test bodies. The fixture exercised preview, JSON/TOML edits and malformed/ambiguous paths. Of 936 edit-flow cases, 180 edited fields, 144 were field no-ops, and 612 were correctly rejected before field edits. This used a reduced AppConfig and in-memory data; it did not run the full AppServer or a whole-file disk save. Do not infer that a field no-op prevents every caller from writing its enclosing file.

Use the exact pin or recheck overlapping historical patches. This patch does not require a legacy patch stack. In particular, do not assume #0186 applies/reverses cleanly as a standalone patch on this pin; it has its own source history in the preset persistence file.
