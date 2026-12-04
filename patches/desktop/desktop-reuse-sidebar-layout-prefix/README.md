# Reuse the sidebar's common layout prefix (B90 Desktop)

Desktop exact base `80b2900c514c694345208111067547eba3a7893a`, one narrow hunk in `src/ui/panels/session_list.rs`. An equal-length sidebar update first compared both slot vectors, then repeated the same prefix comparison before splicing after a late slot change. A single prefix walk now decides both whether anything changed and where the edit begins. Full coverage of both vectors is exactly the old equality case; unequal lengths, suffix search, focusable insertions, uniform-height hint, moving remeasures, and the separately supplied visible navigation targets are unchanged. No persistent cache or snapshot, no sorting/input behavior changes.

`native-fixture.py` extracts both production setter bodies against the genuine linked GPUI ListState. It forwards numbered inert focus identities to the trace, using real native list/plain-slot offset and extent, not synthetic pixel calculations. In production `FocusHandle::eq` compares handle IDs; physical focus, keyboard sequence and rendered scenes are not exercised. 12,500 generated old/new layout pairs followed by an equal-slot/new-navigation update produce identical edit/focus/remeasure sequences, anchors, extents and navigator keys, hash `2fec56fc7bec3ad7`. Four tests pass. Metadata typechecking covers the full patched Desktop test source without linking/launching Desktop. The fixture plus native binary use under 2 MiB of temporary disk.

| 4,096-slot input | Compared slots, old→new | Isolated prefix+suffix decision median old→new |
| --- | ---: | ---: |
| Focus toggled at last row | 8,193→4,097 | 82.44→41.95 µs |
| Moving flag toggled near last row | 8,188→4,097 | 59.71→29.15 µs |
| Same slots | 4,096→4,096 | 36.50→38.01 µs (overlapping ranges) |
| New last row appended | 4,096→4,096 | 28.29→28.51 µs (overlapping ranges) |

The timing compares exact edit-selection statements in one process with alternating A/B order and already-built slot vectors. No timed render or full-app claim. The native whole-setter bench (also logs allocating/freeing native list state) is noisier; unchanged cases overlap and comparison counts are the direct evidence. `queue.log` includes full `b90start` preflight and both orders with B75. Reproduce with matching warmed Rust/Desktop build env and `PIN_DIR=/workspace/scratch/3ba0fff8d310/work-upstream-2315/fresh-1000 python3 native-fixture.py`. No upstream/shared edits or GitHub/CI activity.

Применение: git am 0001-desktop-reuse-sidebar-layout-prefix.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: e6d508937f9a3f29e7326c4cceb383f67fc84894
Дерево: 1d5dd0fb34ebcd21126412d003353567155dc69c
Компонент комплекта: desktop
