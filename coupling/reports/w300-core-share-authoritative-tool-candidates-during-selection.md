# Core: one authoritative owner for the visible tool catalog during selection

**Source:** Proteus Core `1f2dd17e279212ecd23acd61732758c390b496b8`, `crates/proteus-core/src/core/workflow_host.rs::select_tools`, 8 additions / 8 removals. Clean forward and reverse apply.

Before a model request, the host evaluates visible tools (once) and supplies a typed selection hook with an input and an initially identical output. The pre-hook input must remain available independently: an altered bound input is rejected, and even after that equality check the selected output must validate against the original specs. Previously the host also retained a fourth complete vector of specs, including descriptions and schemas. Now the immutable `ToolSelectionInput.candidates` owns the result of the policy evaluation; it is the original for both checks. Only after both checks do its names and safety classes move into compact public candidate records. The compact vector is allocated for exactly N entries and never inherits a full-size ToolSpec buffer. No cache between selections, no reuse between contexts. The hook's public schema, hook metadata, error precedence, settings, visibility and invocation policy are unchanged.

**Native fixture, additional requested Rust live heap relative to entry** (the stand supplies a pre-evaluated synthetic catalog; fixture and original catalog storage are outside that baseline). All tools selected:

| Catalog (schema string bytes per item, not schema total) | Live at hook entry before → after | Peak in selected method before → after |
|--|--:|--:|
| No tools | 31 → 31 B | 771 → 771 B |
| 16 × 256 B | 116,707 → 77,815 B | 118,053 → 79,059 B |
| 64 × 128 B | 442,339 → 294,903 B | 448,047 → 300,611 B |
| 256 × 256 B | 1,868,683 → 1,245,799 B | 1,889,175 → 1,266,291 B |
| 256 × 4,096 B | 4,817,803 → 3,211,879 B | 4,838,295 → 3,232,371 B |
| 1 × 1 MiB | 3,152,281 → 2,101,531 B | 3,153,065 → 2,102,315 B |

Scoped to one selection (hooks may hold their own copies); no whole-app, GUI idle/PSS or latency claim. Names and classifications are copied across the process boundary as before; this patch does not rely on a different representation in the workflow module.

**Checks:** native A/B compiles the *whole exact method body* with genuine contract types and the original `validate_against` implementation, and only inert readers, hooks, cancellation and visibility providers. 280 cases on each source: empty/small/large catalogs, attached vs detached, optional history, runner cancellation, failed visibility/reader/hook, incompatible hook event, altered bound input before disallowed output, duplicate selection, invented or redefined schemas, subset/empty/reordering, return capacity and hook metadata. Separate three-epoch case replaces the catalog between requests, including duplicate registered names with differing full specs, an empty epoch and an independent new tool; prior results remain intact. 144 additional allocator trials. Four genuine tool-selection contract tests pass (including prior-error precedence, duplicate registered definitions, and strict snapshot wire). Full patched Core library typechecked from exact sources against cached native dependencies; no new linked Core executable or end-to-end provider/GUI run. No real accounts, commands, model calls, credential access or user conversations.

Patch SHA-256: `af2c848d2b7752368135c1020692af8df0aee782b4c0c94f1efa841c4c7e9466`.
