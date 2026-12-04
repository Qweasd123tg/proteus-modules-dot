# Stream closing-tab slots instead of building a sampled list twice (B92 Desktop)

Exact Desktop base `80b2900c514c694345208111067547eba3a7893a`. Only tab motion and passive strip synchronization change. A scroll adjustment needs the close-animation membership and stored child indices, not eased widths. It now borrows them directly in the original order. The strip's paint still uses the exact respective render timestamp and exit ease, and consumes these samples as an iterator rather than a separate Vec. Active-tab index compensation, tab ID comparison/scroll requests, original drag/no-active/settled handling and crossing the expiry deadline are unchanged. No new cache or retained reference.

Actual GPUI ScrollHandle and Collapse with the exact production sync/strip composition and inert tab labels were drawn across two panes, close/shrink, repin/expiry and active-pane navigation. Pixel offsets, viewport and active item bounds, closing/pinned order and width bits match in both retention modes (`c5a93a33a16187b2`); the fixture checks a real scroll occurred. No live dragging test, keyboard gesture, physical-frame, whole-app timing or RSS measurement. 6 focused tests pass per side and retention mode, plus full Desktop test metadata-only check. Strict full b92 queue and both-order check with B47 succeeded.

| One sampled step (allocation requests) | Scroll sync bytes old→new | Width projection bytes old→new | Scroll ease samples old→new |
| --- | ---: | ---: | ---: |
| Settled / no closing tab | 60→60 | 0→0 | 0→0 |
| One closing tab | 124→60 | 64→0 | 1→0 |
| Eight closing tabs | 252→60 | 192→0 | 8→0 |
| 256 closing tabs, synthetic stress | 8,189→61 | 8,128→0 | 256→0 |
| Last tab gone, no active target | 96→32 | 64→0 | 1→0 |

Painting retains all required width samples. The drag flag skips scroll updates before/after; the allocator fixture force-samples the paint iterator separately, not via a live drag. Measurements are Rust allocation requests for these slices, not retained memory. Reproduce with warm matching Rust/Desktop build environments and `PIN_DIR=/workspace/scratch/3ba0fff8d310/work-upstream-2315/fresh-1000 python3 native-fixture.py`. Native temporary binaries are removed by the harness; no project, GitHub or CI changes.

Применение: git am 0001-desktop-stream-leaving-tab-indices.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: 99ea40f7a9c45b389e319dc466dae11f7724f17c
Дерево: 4fb168bae0bf3a340faec7ddc2cce6628f737c98
Компонент комплекта: desktop
