# Desktop: stage the history destination before committing Back/Forward

The route history contains at most 128 tab and Settings destinations. Every Back/Forward cloned the entire history after recording the current screen. That copy was only used to restore the cursor if the existing dirty Settings guard vetoed leaving the screen. A no-target or successful traversal still paid for it.

Stage the first available destination as a borrowed Step and check the same guard against the borrowed destination. Commit the cursor and clone the one selected entry only if navigation goes ahead. Dropping an uncommitted step leaves the cursor and both branches intact; it does not search past a vetoed destination. History itself no longer implements Clone. No extra caches, owner state or snapshots. Changes to the document retargeting file are only adaptations of existing assertions to the new API.

The same order is preserved: invalidate any stale navigation first, record the active screen, filter unavailable targets, apply the existing dirty Settings veto, then commit before closing/reopening or focusing the destination. Same-profile Settings page navigation, skipped closed chats and removed extensions, installed global extension targets, reopening preview tabs and recording current screens all use their existing routes. No input binding, tab identity, Settings save/dirty state or wire changes.

## Evidence
- Exact Desktop 80b2900c514c694345208111067547eba3a7893a, clean source. All three owned blobs unmodified by b93start. Strict check on the pin and queued index (queue.log).
- Native GPUI TestAppContext A/B uses the complete production History and Workspace::record_navigation/navigate blocks and actual TabLayout, with inert Settings and document targets. Only Rust visibility is promoted for the test harness. 14 transitions preserve focus on the same live handle role, native layout bounds, visible destination, ordered host calls and preview/operation state across clean/veto/retry/no-target, same-profile page changes, traversal over absent entries, preview reopen and forward. Trace 31650a1e520a2042 in both versions with GPUI retention disabled and enabled. 9/9 baseline and 10/10 candidate tests in each mode, including old navigation library tests and new staged-step test.
- Allocator requested bytes (counts in parentheses) over those exact navigation methods with synthetic history and inert fixture host:
  - 8 clean entries: 1,638 -> 865 bytes (40 -> 31).
  - 32 clean entries: 4,066 -> 677 bytes (61 -> 28).
  - 128 clean entries: 14,530 -> 677 bytes (157 -> 28).
  - 128 with the dirty guard veto: 14,110 -> 245 bytes (141 -> 11).
  - 128 without any available previous destination: 14,334 -> 479 bytes (150 -> 21).
  - 1-entry fresh negative control: 538 -> 479 bytes (23 -> 21).
- Actual candidate Desktop sources + all test modules typechecked with pinned warmed dependencies, metadata-only; frozen test glob ambiguity imports exist in fixture shadow only. No full application link/window, real Settings editor or extension process interaction, portable benchmark, OS memory or FPS claim.

Replay with the selected toolchain: PIN_DIR=<absolute fresh-1000> python3 native-fixture.py; metadata: bash native-typecheck.sh; strict Git or queue validation: bash stack-check.sh. Logs and inputs sealed in proof.sha256.

Применение: git am 0001-desktop-stage-navigation-step.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: b480aaf61223e13b2046837feaea4ca37df623f0
Дерево: 0d57952256ad7af35991192aab849a95b0a556e4
Компонент комплекта: desktop
