# Core: diff behavior-mode fields directly when saving TOML

Core f274f531d8b9a5412cfb65a19e4f67d5b0c92201; Dot e7b38ab8e048cfca04f882e1c7463fbb935de188. A behavior-mode title change previously serialized the entire previous and new definitions into separate JSON trees before the TOML editor decided what changed. It copied even completely unchanged long instructions and tool/hook lists. The writer now compares borrowed fields (text or ordered string slices). Only changed values become TOML. The exhaustively destructured source definition makes a future new field an explicit compiler-visible decision for the TOML editor. This is a reduction in intermediate representations, not a reduction in Rust line count.

Same removal vs explicit empty behavior, stable key order and decorations, same canonical mode spelling as the domain type; no change to permission rules, selection, schema, storage, JSON writer or public API.

Use one version:
- Clean Core or #1071: ready.patch, SHA-256 b30c1a5c1782431b9b7f25f18e4ffae475ae5b72f82d763450f84cd63f79f1ab.
- After #1160 with or without #1071: after-1160.patch, SHA-256 d9c5906c413b0ab0a3e8dd45b53bf2e8332ecd2f78291d73dffc8a0138bbdb13. This keeps the shared decoration transfer. No prerequisite outside these documented alternatives; both forward/reverse checked. No upstream writes.

Native Rust 1.95.0, exact complete Core behavior writer, actual contract fields and TOML editor, minimal enclosing config container. 1,920 writes compared before/after (332 errors), including resulting document even on error; all emitted bytes and diagnostics matched. Three tests passed per build (two stock domain contracts plus unknown-key and empty-list persistence). Compared on clean and cumulative #1071/#1160 in both serde_json modes. Covered absent vs empty lists, ordered/duplicate entries, optional field removals, existing comments/unknown fields, invalid table shapes, newly added and removed modes, and every persisted mode name including legacy Auto. Digest of outcomes: 6d3eb2142a015b8e6d404f013e85d769756c0f3c0864f7b52140929b188944f7.

Native allocation fixture, title-only edit with 1 MiB of unchanged instructions, small existing in-memory TOML document: 2,098,485 to 29 requested heap bytes inside the writer in ordinary-map mode (2,097,741 to 29 with preserve_order, clean source). This excludes document parsing/reading, disk write and application memory; no full product benchmark or full suite.
