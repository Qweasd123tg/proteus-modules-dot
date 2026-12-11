### Core: one owner for TOML field formatting on profile edits

Source: Proteus-core `f274f531d8b9a5412cfb65a19e4f67d5b0c92201`; Dot inventory `474dcebb080ec43fb4d74f7f6f76ed479614e1de`. Standalone `ready.patch` SHA-256: `2291fd3b31394be68ca06615e8654f069f15ba14e8333d4dde61bc4bed815a40`. If #1136 is already applied, use **instead** `after-1136.patch`, SHA-256 `7f97f898a981c2a9ca9858fc55e24045037eab2c421d39169d51f3540fc9b686`; same logical change, not a second patch.

Behavior-definition and model-preset writers each implemented “retain the previous TOML value's formatting/comment” on save, cloning the formatting immediately before discarding the old value. A private persistence helper now moves the decoration into its replacement for both paths, retaining the original key insertion, deletion and error behavior. No schema, JSON, selection or permission changes.

Native before/after, Rust 1.95.0 and the project's toml_edit 0.22.27, using actual TOML writers, real parsed documents, private minimal AppConfig fixtures: 4,608 property cases in each variant (two settings types, nine source shapes, 128 masks, baseline present/absent). Compared entire resulting TOML and all errors, including comments, Unicode, quoted keys, normal/inline tables, nested reasoning, unknown keys, malformed source types. Same digest `e628e060823a59b9569e85c01f4bc03a14d661d43f29ac9a7a2e26ffccea512c` for standalone and after #1136. Forward/reverse apply checked for both.

Single-field replacement with a retained 32 KiB comment: requested allocation bytes 33,191→419 (model) and 33,528→756 (mode). Comment survives byte-for-byte. After #1136, corresponding model case 32,835→63. Writer-local synthetic allocation measurement, not RSS or full config save. No Core/HTTP/filesystem integration test.
