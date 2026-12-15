# ARCH200 · Desktop #0983 · Open a tab without a private route handoff

Opening a known-absent tab now picks its pane and applies the placement in
one operation. The private Target enum and open_target method existed only
to return that decision to its one consumer. A new preview likewise no
longer searches for the same absent tab a second time after taking its
old preview reference.

The existing pane ranking, reading order and neighbor priority remain.
The split callback is consulted in the same cases, before checking whether
the selected pane is locked. An existing preview is still replaced in place;
an already open tab still comes forward without becoming a preview.
Pins, persisted data, visit order and public methods are unchanged.

**−9 product lines** (+24/−33) and **−299 source bytes**, with one file changed.

## Exact patch check

Desktop current: f00a3739aebe3b2aed6db43e5212dc491823747b.
Historical base: 8814d334d39484e34da734d324d1e34ff415cc53.
Dot 59790d8938770ee9795ce37d836d544cb94de488 differs from the recorded
through-#0981 ledger only by a link correction, not ready/fixup/checkpoint bytes.

| Route | Before tree | After tree |
|---|---|---|
| Current | 6e0ab12e796228dfbeffaa7728c5f3c81f2379b0 | 5613ad0d137f88c03919c58c936d700ea10e07ea |
| Pristine historical | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | 7614101c26e696127b7c2f729c84f1b6052bf3be |
| Historical + 127 Desktop patches | f6d229a6538ac9ae248d404ccb9b4fb516fd80dd | 632cbcf3dc0cc274f88d02cd777af2674a175f31 |

Strict forward/reverse and whitespace checks passed. Reversing the 127
preceding patches restored the pristine tree. All 24 Rust files in
proteus-tabs match between corresponding current and archived variants.
Patch SHA-256: e001643169df41ee708000fb58020f7f20444dd7f7c4c1b4156cfab018b2c9a6.

## Native headless evidence

Rust 1.100.1 executed the entire stock proteus-tabs test suite plus the
fixture matrix: **87/87 on each side**. The matrix covered 15,333 cases of
regular opening, explicit pane choice (including stale pane IDs), previews
(novel, existing and stale), and insertion into the pin group. It varied
chat and document identities, mixed-axis/fixed/locked panes, focus, and
split availability. It compared the full serialized layout, pane histories,
validation result, active command-chat selection, and the list of split
callback arguments. There were **720 callback invocations on each side**.

The trace was byte-identical; SHA-256:
71f877f129da471d86a239caff952ff82f91abd0d6e12efdb638068a1ee8f3a9.
The run compares compressed copies of the full test traces and deletes raw
traces and binaries. Native evidence covers the unchanged headless state
crate, not GPUI events, rendered geometry, startup latency, or app memory.
