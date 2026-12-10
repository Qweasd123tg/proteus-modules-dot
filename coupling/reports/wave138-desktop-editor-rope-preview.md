# Desktop: skip editor preview allocation for short text

Target: `Proteus-harness/Proteus-desktop@14b8c88787dfa804b3173440926ede92b866e7eb`. Deduplicated against Dot `architecture/reduce-coupling@df7b31fe130aff5a4f48c62901f3c9872132b316`. This is separate from the history request and scrollbar fixes.

Settings and declarative multiline fields built a temporary string on render by iterating the rope, even when it was short enough to remain editable and the string was discarded. The settings change handlers also rebuilt a preview merely to ask whether to open the editor, and counted scalars again to size it. Use the existing native rope's indexed Unicode scalar and LF-line counts. Materialize one bounded string only when preview text is requested for a long field. An edit reads the same authoritative rope rather than requiring the text string an independent validation callback uses. This does not remove validation or that callback's own string.

**Native scope.** Direct rustc 1.100.1, cached real gpui-kit and Ropey dependencies, no window. 12/12 tests: eight formatting tests, two declarative textarea tests, two differential/allocation fixtures. The production formatter was compiled as-is (unused session title dependencies stubbed), as were the textarea tests and settings auto-grow method against actual TextareaState/Entity types. 6,144 input comparisons passed for fresh and edited ropes: original vs candidate presence and exact preview bytes, including LF/CRLF/Unicode separators, trailing whitespace, combining marks, multibyte characters and both thresholds. Existing prefix read-bound checks passed. Rustfmt, diff --check and clean-index git apply --cached --check passed.

**Synthetic allocation probe**, allocator/reallocator calls and cumulative requested bytes, per invocation, input construction excluded:

| Input | Render preview, before → after | Edit size + open decision, before → after |
|---|---:|---:|
| 2,000 Cyrillic scalars, 4,000 bytes, remains editable | 11 / 8,312 → 0 / 0 | 10 / 8,184 → 0 / 0 |
| Seven LF breaks, 14 bytes, remains editable | 3 / 152 → 0 / 0 | 2 / 24 → 0 / 0 |
| 1,000,000 ASCII bytes, needs preview | 10 / 4,216 → 10 / 4,216 | 9 / 4,088 → 0 / 0 |

Long preview generation still allocates its output, as expected. The edit probe covers the size and preview decision, not all allocations in editing, rendering or GPUI. No full Cargo/Desktop build, window interaction, FPS, memory footprint or user-visible latency measurement. No public protocol, workspace settings, editor content or focus changes.

Patch SHA-256: `fb4a9724e0aad70ad4b9f2a0e57e189f932457618ddc0ac015be7bb201f94388`.
