# TUI Find: skip rehash of stable long assistant text on query edits

Candidate only; no shared-tree edit/publication. Base ce0fb189766649bf7780018b6e11c98e517b1fb9 plus cumulative accepted/rebased prerequisites (#1303 exact direct mutation and prior Find helpers). Exact pre/postimage IDs in candidate.patch; git apply --check against cumulative root passes. SHA256 4f581a4163977a5e39138ebe502a6626ea4c94faf0ee3e210aed56ca57721665; patch-id 3800d83e989e80d62ff7f3c1cb66cf9520664500.

## Route and proof

Find query edits reset cached counts, then markdown_count hashes the entire raw source again, even if parsed blocks are unchanged. Minimum warm work is matching fresh query against existing parsed blocks. Skip raw digest only for assistant text >=64KiB using exact MessageKey+text ordinal, session and stable store revision, with an actual retained parsed entry. No source body retention.

* visit_find_parts inside Data.read has no parser/plugin/mount callbacks; exact assistant text Spec carries physical key/ordinal. User/compaction are never certified.
* Store::edit_parts touches actual MessageKey, authoritative starts/ends use it; direct append touches touch_text_append or touch_message. Insert/upsert/window/revert touch shape/content. Log.touch marks unflushed even when dirty entries coalesce; Data::write/write_tasks flush before consumer callback. Data::flushed_revision is unavailable in a batch.
* FindInner::recompute unconditionally takes prior certificate before callbacks; restores only after a complete scan, same session+flushed revision, no nested scan/close, still open and pattern present. Parser/pin callbacks happen after store read; any changed revision clears certificate. Cache clears/retains cannot insert stale sources outside recompute. Duplicate logical key with different physical identity uses original digest. Existing collision semantics unchanged: certified same physical source at stable revision yields same digest that the original would compute. Changed source, batch, rebind, unknown revision, changed physical row, compaction, small source, absent parsed entry all use original hash. Shown-only entries still hash. No public ABI/IPC/pin or non-TUI changes.
* Cache entry 56→64B, +8B per existing parsed group (3.2KB for 400 one-part messages; actual part count can exceed message count). No retained extra body or detached cache. Two session/revision checks and sequence guard per recompute are not timed in helper controls. Idle warm query is intended route; unrelated store changes or active stream conservatively reduce hit rate.

## Phase measurement only

Exact optimized source extraction of markdown_count, actual FindPattern/regex and cached-block count, existing pinned regex/memchr, rustc1.100.1 CPU8. 7 adjacent old,warm,old,cold process pairs per fixture; actual raw bench.txt. Medians (old14,warm7,cold7):

| Input/query | Old | Warm stable | Cold changed or uncertain |
|---|---:|---:|---:|
| 256B absent |243.832ns|246.335ns|271.671ns|
| 4KiB absent |2.050µs|1.985µs|2.042µs|
| 64KiB absent |30.582µs|10.617µs|32.283µs|
| 1MiB absent |496.862µs|188.218µs|432.011µs|
| 4MiB late hit |1.950ms|0.636ms|1.994ms|
| 1MiB dense |690.320µs|306.835µs|633.799µs|

Paired warm/old median ratios .963/.982/.339/.410/.319/.474. Cold/adjacent old 1.061/.982/1.090/.858/1.042/.856; old/old A/A .930/.996/.961/1.085/.873/1.098. No consistent cold slowdown; noisy 256B and 64KiB cold +6–9% paired and added outer guard unmeasured. Native ordinary controls required. Not an app/FPS/memory performance claim.

## Equivalence and remaining native gate

Exact source-extracted unit 2/2 (`unit.txt`): changed query on certified source, duplicate physical row under same logical key, same-length edit after invalidation, unknown revision and settings fallback, cache-entry size. Actual integration fixture uses >64KiB unmounted Markdown and store session.text.ended same-size edit, repeated warm query and exact matches. Native tests pending; serial root commands: CARGO_BUILD_JOBS=1 cargo test -p opencode-tui --lib cache_tests ; CARGO_BUILD_JOBS=1 cargo test -p opencode-tui --test all find::. Check ordinary actual Find, window, rebind/close/reopen/plugin behavior. If revision churn prevents meaningful gain or native ordinary controls regress materially, HOLD. No forced patch.
