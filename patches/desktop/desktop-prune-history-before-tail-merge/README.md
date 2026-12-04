# Desktop: prune the archived history prefix before merging the live tail

Going back down to the live edge of an archived history appended the resident live tail and only then trimmed the archive. A full 200-row archive could grow its vector to 400 slots to append a 50-row tail, immediately remove 50 stale rows and still reserve 400 slots. The trim also moved the newly appended rows in the vector.

Plan the same bounded trim over the existing archive and incoming live slice, then remove the old prefix from the physical buffer before appending the retained tail. Return the original append-then-remove splice sequence, leaving logical coordinates and the list's anchor untouched. No change to page requests, cache limits, mandatory visible rows, context-seek accounting, replies, identities, stream events, or latest/already-overlapped behavior. Allocations are unchanged when no rows can be evicted.

## Evidence
- Desktop afe983453c216e8da50f6e935be5c788995b8ee4, active carry includes the tab, navigation, and timeline patches. Owned blob unchanged. Strict forward/reverse application of all four patches produced the same tree (queue.log).
- Exact extracted History and Transcript methods, actual GPUI ListState logical offsets and scrollbar extent, plus the existing history/payload tests. Native synthetic checks preserve row keys, text, dates/image and tool/task identity, archived range, context-seek counters, ordered splices and the anchored row/pixel offset across no-op, overlap, caches with/without spare, byte-pressure, and out-of-window visible bound cases. No native full window or real provider. 264 topology and budget cases give trace 3ca377315a1a7e5f; 54 tests each before and after in both environment mode cells; actual feed is a direct headless ListState, not full rendering.
- In the 200+50 no-spare fixture with 200 remaining rows, allocator requested 41,760 -> 64 bytes, vector capacity 400 -> 200 slots, two reallocations -> zero. In the already-spare 250-slot fixture, 160 -> 64 bytes and unchanged capacity. Byte-pressure context-seek fixture: 34,272 -> 64 bytes, capacity 328 -> 164, same 114 rows. Fixture containing images: 42,768 -> 1,072 bytes, clone cost still paid for kept images.
- No-trim small 8,352 -> 8,352 bytes; visible-prefix-required growth 41,632 -> 41,632; already-overlapping no-op 0 -> 0. Isolated tight-window medians 6.5–7.0 -> 4.7–4.8 microseconds, not interleaved across binaries; no timing benefit claimed for the already-spare and no-eviction negatives. Do not extrapolate to process RAM, whole launch, network, or FPS.
- Actual combined carried Desktop and candidate test-crate metadata-only build uses exact local Tabs/Terminal sources and pinned warm dependencies with the existing four GPUI fixture-only imports. Full Desktop link not attempted.

Replay with PIN_DIR pointing at fresh-1000 and pinned Rust/native toolchain env: python3 native-fixture.py. Git stack and metadata: bash stack-check.sh / bash native-typecheck.sh. Candidate and logs sealed in proof.sha256.

Применение: git am 0001-desktop-prune-history-before-tail-merge.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 008f977b3fc170003f85b47f49b030873a6cdde9
Дерево: 0e076ed7f44351f5e221e683ec2943e9f396dafe
Компонент комплекта: desktop
