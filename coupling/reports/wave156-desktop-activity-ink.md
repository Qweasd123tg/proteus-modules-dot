# Project one colour for the activity strip and question pager

**Desktop** `14b8c88787dfa804b3173440926ede92b866e7eb`; **Dot dedup** `4d661abe8a676fca88091c1908e1c9497c124b67`. `desktop-project-activity-ink-without-cloning-the-theme.patch` (SHA-256 `7ce9eae75f0be6f562a4d54043091a1827ce05e3066642321a8e07a1d28312b8`). Exact-index apply and apply after adjacent #0594 both passed.

Two render functions cloned the entire GPUI theme before a mutable UI operation, only to read its muted foreground. This happened for the Core chat activity strip even if it ended up empty; rendering a question card could make a second clone. Both now snapshot just that one colour at the **same point**. The strip’s chevron and summary and the question pager receive exactly the same ink, including if the theme changes during construction of the child controls. No new helper, cache, theme token, or ownership between components. The Codex-specific early return is unchanged. This is not a change to approvals or answers.

**Evidence, pinned Rust 1.100.1 x86-64:**

* Release-codegen probe against the real built GPUI `Theme` / `Hsla`: these types occupy **15,336 B** and **16 B**, respectively. The old expression's optimised assembly still calls `memcpy` and increments shared reference counts, even though the callback may not draw a label. The new expression loads and preserves one 16-byte value, without those operations. This is evidence for a local copy avoided, **not** a measured PSS saving, a frame-time result, or a guarantee that the whole UI stack frame shrank by 15 KiB.
* Type-checked both complete, updated `activity_dock.rs` and `question_card.rs` plus the real input-draft implementation against GPUI, GPUI Kit and Proteus contract types (`--emit=metadata`; minimal application/style/animation facades). No window or full product build.
* Ran the six original native activity-state tests in isolation: 6/6. A source comparison also verified that the two captures and three colour-use expressions were the only changes across the two files. Button order, selected activity, click listeners, visibility, and feature composition are untouched.
