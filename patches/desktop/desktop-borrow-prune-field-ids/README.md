# Desktop: borrow widget IDs while pruning field state

An accepted widget tree already owns the IDs required by field reconciliation. Preparing a new tree copied each such ID into a temporary membership set, then copied the ID of each retained control again just to check that set.

Let the tree visitor expose the lifetime of the borrowed root and keep &str IDs in the temporary set. The visitor order and distinct widget namespaces are unchanged. Native field maps still own their original keys and state. The long-lived shared RichText/Content duplicate sets still own the IDs they need for layout parent handling. This is not a cache, a protocol change, or a change to which control is drawn, selected, or disposed.

## Evidence
- Exact fresh afe983453c216e8da50f6e935be5c788995b8ee4, checked both owned blobs against the current carried Desktop index and applied strictly to fresh and the carry. Orders with Tabs, Navigation, Timeline and History match (queue.log).
- Focused native fixture compiles unchanged protocol deserialization, validation and Node traversal plus both exact prune bodies. 324 accepted-tree scenarios compare key namespace, retained pointer/selection, cross-variant collisions, closed disclosure, unselected tab, nested sortable, stale field disposal and owned shared-duplicate IDs after the root expires. Direct assertions require the original state object, not just equivalent values. Inert field tokens stand for GPUI entities: not a window render, click, or GPU benchmark.
- Actual fresh Desktop plus carries and candidate all test modules metadata-typechecked, with exact fresh Tabs/Terminal local sources and pinned warmed dependencies. The existing fixture-only four GPUI imports are not part of the patch. No full application link, FPS, startup, or whole-app memory claim.

Replay with PIN_DIR pointing to fresh-1000 and selected Rust/native toolchain env: python3 native-fixture.py; strict coapply and metadata: bash stack-check.sh / bash native-typecheck.sh.

- 32 native tests before and after. Accepted-tree trace 6d16675908df06f0 is identical.
- Replacement prune allocations (count, allocator-requested bytes): small 28/1,858 -> 3/748; 256 mixed fields 499/59,740 -> 8/25,628; 1,800 fields 3,449/372,384 -> 10/102,460; 1,800 plus duplicate aliases 3,480/503,826 -> 15/102,672. Remaining allocations include the set itself and intentionally persistent aliases. Steady case and unmatched-small tree shown in proof.log.
- Steady isolated medians, independently compiled binaries (not interleaved): ~2.19 -> 1.43 microseconds for small, 62.9 -> 38.4 for 256 mixed, 449 -> 337 for 1,800. These are pruning only, excluding wire decoding, view layout and paint; ranges overlap.

Применение: git am 0001-desktop-borrow-prune-field-ids.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: a246e13ca7810ba03902436d0de23ff445942957
Дерево: 186a7b6d32919c1862ac865b67706e581fc48a28
Компонент комплекта: desktop
