# Proteus Desktop: five client-visible patches

- Exact audit inputs: Dot `360479fb`, Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`.
- Scope: `#0164`, `#0170`, `#0175`, `#0181`, `#0187` only. No changes proposed or published.
- Connector-fetched patch blob IDs and the seven exact upstream file blob IDs were verified before application.

## Composition and precedence

All 120 permutations passed strict forward checks, application and reverse checks; every reverse operation sequence restored the original seven source files. Every applied order produced the same combined diff SHA-256 `dd558a20a427627d8d67e694971a674ac1df888d0611e56187dccfb5005c7dd9`. No textual prerequisite or ordering constraint within this set.

- `#0164` passes existing before/after anchors to frame classification and selection. `#0175` invalidates a retained row immediately after a splice when it crosses index zero. Neither substitutes for the other or changes the history request gate.
- `#0170` projects row visibility and footer lookahead from the active transcript slice. `#0187` independently establishes that clipped Codex windows cannot prove the last turn complete. On the same row identity, a real tail transition still invalidates the footer owner.
- `#0181` keeps same-line streamed Markdown prefixes but withholds an obsolete tree after source replacement. It does not add requests, alter queue admission or own timestamp/copy decisions; composed GPUI measurement and selection were not checked.

## Combined synthetic test

One exact extracted Rust test passed after composing all five. Using the actual merged visibility closure, footer policy and chain owner, a deliberately stale secondary index does not expose the collapsed child. Earlier confirmed footer remains visible. The final incomplete footer stays hidden at an archive ending before the newest page. Bringing back the newest page with the same owner key shows the final footer and invalidates its folded range once. Parent traversal, affected-row calculation and footer logic were taken from source; list/window, tool progress and UI objects were inert stubs.

Not covered: native GPUI or Wayland layout/anchor behavior when an async Markdown replacement settles while history prepends/trims, actual Codex continuation/clipboard, GPU/FPS, full workspace build. A single native case combining those events on an archived conversation would be the next integration check.
