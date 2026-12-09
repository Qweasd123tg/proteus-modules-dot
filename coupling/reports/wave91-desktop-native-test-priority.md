# Wave 91 — combined compatibility and native test priority

Exact Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` and Dot `ef2b418aac0a079325b037087bbd21316c78da89`. Checked the exact published bytes, not a fresh reimplementation:

| Artifact | Git blob |
|---|---|
| C: lazy composer view pair, Wave 84 | `74c55d90e58865e8a5460848eb392d7b8e624f18` |
| A: activity projection/order, Wave 89 | `22b11b8cd63792c223f6b836fa227d9b13e0dc26` |
| F: opt-in fake saved child tail, Wave 86 | `7de07d7a1cb1767d2f1debdf055fdabc40e7c826` |

## Compatibility checkpoint

- All six forward orders give the identical 11-file thin exact-postimage tree `c9a584c3b559444fbfdf677fbf51b53fb4cc71ec`; reversing each order restores `fc90e159d3edbb473312a8c2a19efc0aa7679290`. Strict index/whitespace checks passed. Each source file was verified against the pinned Desktop blob map.
- Repeated all six orders atop the existing full index with the verified 94-item Desktop queue and #0326–#0327: `f2bc9badd2b5255167e4f54f723f34ec581b5be0` → `7b9fe9d254745fb3f2a7c8ba464f80a46127c9ac` → original. The other inspected late Desktop headers through #0334 only touch release/tooling paths and do not overlap; those disjoint patches were not re-applied as part of this lane.
- Existing Python chat-spaces suite run on C+A+F combined state: **13/13**, loopback only, including default not exposing /history/page and exact opt-in response for childA. This checks the fixture, not either candidate's Rust or a deployed app. No Cargo, GUI, provider, release, or real chat was run.

Logs: order-check.txt `6f2ddf1b4ad57ca3073b0b82b52133a0f2a55297d13e9412067400a5d76715d9`; combined-python.log `3ade2b0015fa5c8e0ebf28ad6b166a23805efd08e9f0b50a7b21879a2920e5a3`; Dot header inventory `0fd6396fcb06a030b0feeae5fdad87575fc06b6c2249b98ba1049b9a59242e27`.

## Run composer first; don't mix its measurement with activity

1. Once a pinned Rust/GPUI environment exists, start with `composer_views_project_state_on_first_render_and_keep_identity` and `saved_chat_is_lazy_without_pump_or_session_commands_and_retains_final_state`. The first builds markup directly; the second proves construction stays dormant, not genuine focus or child layout. If only one additional compiled fixture is feasible, use the existing `retained_readonly_detach_is_atomic_when_the_window_opens_or_fails` setup with a **real synthetic Chat** rather than its inert view: unopened then mounted detach, failed destination-open, focus and draft/selection/undo in the destination, editor identity unchanged, each wrapper ID created once after eligible mount; zero wrapper creation for the retained saved-only child even after rehost. This yields a deterministic test of the actual saved-child benefit (two wrapper entities removed, no bytes/FPS extrapolation).
2. First window-system fixture: use exact `examples/performance/chat-spaces/run.py --saved-child-tail` with a prebuilt pinned Desktop, new output directories, local synthetic A plus childA and empty/inert extensions, no user profile and no sending. Run baseline F and candidate C+F independently, leaving A out of both binaries to isolate C. Confirm A's enabled/disabled send affordance after ready; type a synthetic unsent draft, select text, detach A, and verify destination focus, visible draft and undo with no duplicate input in source. In a separate run open childA under A and detach it: the history marker is visible, no composer is mounted, and while retained it neither resumes nor acquires a writer. Inspect http_received/trace: only the child tail GET for naturally loaded childA, no child /resume, /resume/stream, /events, /config or /config/local. Do not use unrelated B switching as an acceptance requirement on this limited fixture: current Desktop tries POST /resume/stream and only falls back on 404/405, while this fake handles /resume and may reject that stream route with 400. The initial attached A is a separate /bootstrap route.
3. Native acceptance is about first mount and rehost safety. Correlate the two wrapper counts with actual rendering via test-only entity creation observation or equivalent probe. Don't use PSS/FPS measurement as the first acceptance gate; two retained view entities are a fine-grained ownership win and an ordinary fully shown composer still creates them.

## Activity second and only where it does work

Run `activity_order_is_the_full_catalog_order_filtered_to_visible_surfaces` and, if needed, exercise actual discovery of the pinned 13-pack bundle and one synthetic mixed/user override. Compare same active/disabled activities and order under sorted unique input, mixed source fallback, and exact first-winner handling; no need for a full GUI release smoke for this source property.

- **Default stock:** 13 pinned packages have zero activity surfaces, default saved order is empty; both algorithms already make 12 ID ordering comparisons and reject each package. Do not expect a material default render/heap gain.
- **Custom stock order:** first useful performance input is the *same 13 packages* with a persisted complete/reversed order and no user root, repeated ordinary Core-chat view refreshes, comparing F versus A+F independently of C. Establish actual comparison/time change on that branch; 273 → 12 was only a source model. Optional two inert activity packages can exercise presentation order. A mixed user root is primarily fallback parity, not promised speedup. Leave A on hold absent a measured useful case.

References: [exact Desktop](https://github.com/Proteus-harness/Proteus-desktop/tree/f4c129e9fefeb143a3ff568445f532fd6d0ec19b) and [pinned package manifests](https://github.com/Proteus-harness/Proteus-desktop-extensions/tree/3b1141183d29c7ba24ef91b8a4daff7e73023c25/packages). No product change was made in this checkpoint.
