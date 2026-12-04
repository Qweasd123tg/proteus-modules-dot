# Desktop: scan only unindexed timeline row ranges

When the server turn index already covers a prefix of the displayed document, the gutter collects only unindexed user prompts. It derived that output by scanning two whole slices (the displayed history and live transcript), computing positions for every user row and filtering afterward. A displayed live tail could thus be walked twice although none of its rows were needed.

Intersect the wanted absolute range with each current slice before scanning. Visit only the uncovered bridge of an archived window and the uncovered live suffix, in the same order. Once an index covers the full loaded prefix, both scans are empty. Offset arithmetic continues to report the same absolute logical row; ranges outside, touching or reversed give no rows. No persistent state, new allocation, page request, fallback semantics, selection, UI primitive, wire field or network behavior changes. The update guard still skips unchanged revisions and ranges; this patch only affects a rebuild with a usable saved index.

## Evidence

- Desktop afe983453c216e8da50f6e935be5c788995b8ee4 + only queue carries #1707 and #1710. Owned timeline blob identical to fresh upstream. Strict cached application independently and all three patches in both orders, same tree in queue.log. Shared sources/index unchanged.
- Native extracted exact production update bodies, actual Entry/Role and Pinned Contracts plus native GPUI Bounds/Pixels and production measured viewport/mark projection. Only self was spelled as an explicit fixture parameter to run both bodies in one process. Body-state/current-cursor fixtures are inert; no live desktop, networking or widget draws. 47,616 parity cases including overlapping archived/live windows, same and common-prefix revisions, next revision, empty/inverted intersections, no cursor, no range, wrong-session index and loading fallbacks. Byte-equivalent logical row sequences, highlighted ordinals, marker targets and loaded-row lookup; geometry/projection trace 41f3301f40e35c83. Three native tests, small isolated executable; no GPU frame, actual click or memory regression claim.
- Exact row-role visits before -> after: covered live window 50 rows 100 -> 0; covered archive 200 plus 50 live rows 250 -> 0; four newly live rows after the cached prefix 100 -> 4; archive overlap plus live suffix 280 -> 100; synthetic long live tail 8192 -> 116. Alternate-session fallback unchanged 200 -> 200 and unchanged layout 0 -> 0.
- Isolated uninstrumented medians over 25 interleaved rounds: covered archive 199 -> 21 ns, four live rows 84 -> 22 ns, archive overlap 209 -> 93 ns, synthetic 4096-row live segment 5356 -> 98 ns. Workload sections are small and noisy; no whole-app latency or FPS extrapolation. No stable benefit claimed for missing-index controls.
- Actual fresh carried Desktop + candidate test-crate metadata, freshly typechecked included Tabs and Terminal source crates against pinned warm deps. Uses the four existing fixture-only GPUI test imports; no application link or tests run with that metadata build.

Replay with PIN_DIR pointing to fresh-1000: python3 native-fixture.py using selected warm Rust environment; bash stack-check.sh; bash native-typecheck.sh for metadata. Logs and inputs sealed in proof.sha256.

Применение: git am 0001-desktop-timeline-scan-unindexed-ranges.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: f26a4f549fc919fedde1a6fb232fa1c8d9ed1ab8
Дерево: 53ccf309024fb93f90b0a4405a54432a6cbb2f4d
Компонент комплекта: desktop
