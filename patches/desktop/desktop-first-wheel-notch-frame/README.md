# Desktop: consume an already-replayed wheel notch before the frame draw

**Owner:** Proteus Desktop. Exact fresh afe983453c216e8da50f6e935be5c788995b8ee4; frozen B101 carried queue e8d669a5e3a7a585ddb78f5a4329f53e237791ae. The candidate independently applies to fresh Desktop and full queue in either order, including B98/#1728 (middle-button input) and B100 (turn index). Verified tree hashes in queue.log.

## What was wrong

With motion enabled, the window-level wheel layer creates one fractional pixel event per frame out of a discrete line input. After the last idle callback has drained, the first such replay reached the chat only after GPUI had taken this frame's callback queue. Setting up the normal ChatList callback once more made the first anchor movement wait an extra dispatch. A chat callback already taken before the root callback had the same problem: it could consume its idle step before the notch arrived.

## Change

Mark only the synchronous frame replay of a discrete notch (not direct pixels, touchpad fling, or deferred Ctrl normalization). The existing chat step can join the end-of-effect work **before the upcoming draw** if the prior measured layout still grants wheel credit. When an ordinary chat step is already taken and a notch is pending in the same window, defer that same guarded callback to the end of the current effect cycle. This keeps one pending chat step through the input dispatch regardless of callback order. No new persistent per-chat state, change to GPUI callback semantics, input target, wheel fraction/rate, speed multiplier, motion preference, propagation or layout credit. Motion received by a nested control still does not reach the chat. The existing selection callback happens before the offset; the candidate does not move any scroll action/seek, page-edge or middle-action code outside the existing step.

## Verification

- Exact production root capture/replay including fling, exact carried scroller schedule and before/after frame step/motion math, exact production WheelScroll, genuine GPUI TestAppContext mounted root plus ListState using real line/pixel/native input and real Window effects. Synthetic timestamps (16 ms cadence), simple rectangular rows, tooltip/motion preference/selection data and non-wheel history/seek/tail fixture boundaries. The selection hook measures the offset at the **actual location of the production call**, rather than claiming real text/clipboard geometry coverage.
- 16 tests in each of A/B × GPUI view retention on/off. For an idle 3-line notch, first anchor movement **dispatch 2 → 1**. Before first paint 0 → 15.93777 px on dispatch 1, unchanged final destination 78 px. If root precedes an already-queued chat step, both move on dispatch 1; if chat precedes root, before misses it and after moves. Both measured callback counts exactly two and exactly one full chat step; retirement/native rearm is exercised after movement. During the rest of the isolated glide the existing measured gate permits at most one full step per callback delivery. No advance before real layout when wheel credit is invalidated.
- Negative controls: raw Touchpad Pixels, zero-delta Ended, no-motion Lines, deferred Ctrl Lines/Pixels; large Ctrl Lines honors first 200px layout cap and then the exact remainder; nested Ctrl wheel reaches only nested consumer (same 28 fractional events totaling 260 px; no chat/selection motion), horizontal rejection, mid-glide cancellation by opposite notch, opposite direction after settling, native clamped end, stale window/generation, burst credits, and inertial elapsed-time tests. No new notification/early scrolling for raw or nested cases.
- Full carried Desktop **test-source metadata** verified with the existing lock/dependency inputs, rebuilding only local Tab/Terminal metadata where the exact fresh source requires it. No full product window/build, physical compositor or frame-time/FPS measurements. A one-dispatch change on this measured path is not a claim about FPS, touchpad momentum generally, or streaming Markdown.

Применение: git am 0001-desktop-first-wheel-notch-frame.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 8cb1177ad65753f8e9836648b3cdf7f74ec83acf
Дерево: f5f4d14b1058386a4f20ab6a9c4c78b9d33aa6b4
Компонент комплекта: desktop
