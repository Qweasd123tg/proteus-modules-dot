# Desktop: skip idle tooltip writes during scroll reports

**Owner** Desktop. Exact afe983453c216e8da50f6e935be5c788995b8ee4, frozen B102 Desktop queue index fresh-queue-index.6gy_2vwb. Only src/ui/tip.rs and vendor/gpui-base/src/tooltip.rs. Strict application to fresh and frozen combined queue in both orders in queue.log.

The root wheel layer dismisses tooltips on every precise report. Before, Desktop always mutably leased the overlay entity, even when its data and timers were already empty. That lease increments GPUI's update generation, despite hide producing no notification. When multiple reports are handled between draws, the real scrollbar may add another owner's notification for confirmed offset movement. The wheel path can classify that extra notification as scroll-only, but only if no unrelated entity was written. Read the existing overlay state before leasing it. Actual presentation, transition, hover grace, pending show/hide timers and keyboard/pointer suppression retain the same behavior. No mirrored state, policy/permission/route changes, change to input propagation or timing, or meter changes.

### Mounted native proof

- Exact app tooltip dismiss + carried wheel layer, exact Base tooltip source, warm native GPUI, actual Base Scrollbar with TrackScroll DIV or virtual ListState (opaque sidebar/settings-shaped controlled scene), fast-frame retention on/off and layer selection on/off. Expanded painted primitives and measured scroll anchors match exactly across A/B, also versus layers disabled. 12 tests in each four-cell before/after × retention run. Test-only fixture explicitly selects non-accessibility native layer path where eligible; production accessibility settings unchanged. Max native fixture ~12.87 MB, no lingering binaries.
- The harness originally drew an extra frame after every native callback. Public layout counters measured the dispatch had already drawn in **42/42** cycles, so the final ordinary test only paints manually when dispatch did not. Single precise report per cycle (40 measured), both versions: native List 40 composites/0 repaints; div 40 composites/1 repaint; layout unchanged. Still 40 → 0 idle mutable overlay leases.
- **Three native touchpad reports per draw cycle**, 40 measured cycles, retention/layers on:
  - Actual BaseScrollbar + ScrollHandle DIV: **0 → 38 pure scroll-layer reuse cycles**, total composites 2→40, repaints 2→2. Layout count 40→40.
  - Actual BaseScrollbar + native ListState: total composites 40→40, repaints 0→0; measured layout calls **314→76** (about 76% fewer). View builds 40→40.
  - Idle overlay leases **120 → 0**; with layers or retention off, native layout work unchanged. No change to the painted scene or anchor.
- Actual pending, visible, transitioning and grace-state overlay still get one mutable lease to dismiss; delayed callbacks do not bring it back. Separate vendor wheel-notify receiver test 1/3 reports per cycle: 0→10/12 pure composite frames with idle app capture; no-tip positive gives 10/12, legitimate mutation of the owner's content remains 0/12 on both.
- The bundled native artifact compiles the two production code paths plus unchanged vendored primitives. No full Desktop Cargo suite/link; full rebuilt dependent metadata alone would exceed the lane's disk cap. These are headless work counters in the stated scene, not physical FPS/event-to-present, general touchpad improvement, user-machine figures, or a claim about the Chat's custom list.

Source discriminator: GPUI Fast lease_erased -> note_update → change_count used by fast/layers/wheel.rs::end_dispatch. Other unrelated edits still cause that path to refuse scroll-only attribution. The niche production topology exercised here corresponds to the ordinary scrolling container + scrollbar found in the Settings frame, not to all extension surfaces.

Применение: git am 0001-desktop-avoid-idle-tooltip-write-during-touchpad.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 30ad2c46966ad9544d0212cc16e388af35d7fb63
Дерево: 4b009938a7925e9313dd1aad14ed984fd163727a
Компонент комплекта: desktop
