# ARCH201 · Desktop #0989 · One owner for editing model fields

The model editor previously had one field assignment match for ordinary input
and another for restoring the saved representation. The ordinary setter now
disappears; each field has one assignment and picks saved data or decoded
input in that arm. The model ID already has its exact text form, so it does
not need to render the saved ID just to compare it with the input.

This preserves the distinction between an absent effort and an explicitly
stored empty value, and restores the original effort list behind a lossy
comma-separated caption. Numeric validation, its error and the unchanged
draft on invalid input remain. The model switch's UI owner, saved alias,
provider and role selection, permission/write gates, and submission procedure
are untouched.

**−9 production lines** (+26/−35), **−226 production bytes**; test adaptations
net +2 lines.

## Exact patch check

Current Desktop f00a3739aebe3b2aed6db43e5212dc491823747b.
Historical Desktop 8814d334d39484e34da734d324d1e34ff415cc53.
Dot 921ddac5efa8f5536891d7fa14af05430c907d1a through #0987.

| Route | Before tree | After tree |
|---|---|---|
| Current | 6e0ab12e796228dfbeffaa7728c5f3c81f2379b0 | 8f2d8115917a8e30771dc11c503e98c65ce52fc5 |
| Pristine historical | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | be6a2a6fc8310e651ff24dd095ef58223900b5c1 |
| Historical + 129 patches | ac85572f04a85b227378f30f5a6a38dfe49166a5 | e5c638620fedf435163e7f8cf3eac5f52e6ade9f |

Exact apply, whitespace and reverse passed on all three routes. Reversal of
all 129 preceding patches gets back to pristine. The two function slices and
the preset/reasoning wire DTO definitions are identical between corresponding
current and archived variants, including their different Core pins.
Patch SHA-256: d46d20dbcc1443a744244ed611db06adcb603647d2e22ab50341c0fef0e56e1f.

## Native scoped A/B

Rust 1.100.1 compiled the exact field editing/display functions and exact
ConfigBuilderModelPreset and ReasoningConfig definitions from each Desktop's
pinned Core contract. Both variants passed **3/3** fixture tests. The matrix
compared **45,776** edit/result records, including **8,056** refusals and
**2,612** restores of an exact saved field. Each record also checks that the
other fields are unchanged and the resulting preset round-trips through its
real JSON representation. Both full traces agree byte-for-byte (SHA-256
34c42c8de53c9e8ba6a5f4c630dc935804c0fac68434b55530753812ab0bb493).

Separate checks cover numeric bounds and opaque/empty saved values. Existing
Desktop test call sites were switched to the same editor method with no saved
baseline; the whole settings test crate, UI focus/keyboard, HTTP write,
provider and GPUI were not run. A/B applies only to the tested field edit;
no overall latency or memory claim.
