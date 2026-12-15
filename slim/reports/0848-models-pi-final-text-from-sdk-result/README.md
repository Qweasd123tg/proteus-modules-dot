# Pi Workflow: one final projection owned by the SDK's accepted assistant result

The Pi wrapper was rebuilding a `finalText` string on every successful sample
but only returning its last value after the native loop. It now takes the last
accepted assistant row from the pinned SDK's existing `runAgentLoop` result and
joins its text parts once, on success. It does not consult the persisted history
to reconstruct user-visible output. All model replies and tool results are
still journaled, and the continuation/finish decisions, tool bindings,
permissions, checkpoint acknowledgments, provenance, SDK payload types, and
cancellation paths are unchanged.

On the pinned Pi 1.5.2 workflow, `runAgentLoop` returns its existing
`newMessages`; after each returned sample it appends the assistant supplied by
`finishedStream`. It adds tool results as separate `toolResult` rows and does
not rewrite text. Proteus's local event observer does not handle or change
assistant rows. The output lookup excludes tool/system rows, and its default
is still an empty string. Text from earlier samples is not folded into the last
answer; its own whitespace and empty fragments are still joined with LF. The typed
`ContentPart::Text` contract uses a string at the Core boundary; this
verification is not a commitment about getter or coercion side effects on
unsupported injected JS objects. SDK behavior is checked at the real installed
boundary and should be rechecked on a pin change.

One file, **+6/−9 product lines; −8 installed JS bytes**. No test-only edits in
the patch, dependencies, lockfile, or protocol changes, and no app latency, RAM,
GPU or benchmark claim.

## Exact variants

| Source | Pre-patch tree | Patched tree |
| --- | --- | --- |
| Latest Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3` | `11d6db9db6fc6f40210194acf25e5764391cb2c5` | `40f205c9b392032cda7d8254431c59dbf1945cf5` |
| 166 applicable Modules patches through Dot `c5424e57746f29c4712c59f6cd5347c53a1f13a2` | `8657e13a18907f37b3960e423778f90269c78805` | `64db9181a3f8efe7e4add4d19e32bfaec29aaefa` |
| Pristine Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `60e0cee5ec76e314a2be09b7f1ebe28e504b22c9` |

Use the ready patch for latest/archive. The mutually exclusive pristine
alternative has the same change but matches the older loop scaffolding.
Strict forward, double-apply rejection and reverse verified with exact trees.
Archive ledger includes #0841's after-0835 variant, #0831/#0843 primary and all
earlier applicable patches; it does not add optional experiments or #0838
fixtures previously classified as absent in the historical series.

## Installed evidence

- Real pinned Pi SDK and the installed worker on synthetic Codex and OpenCode Go
  profiles, replacing Core callbacks and model/tool outcomes with inert local
  fixtures. **376 identical JSON-RPC frames (529,768 bytes)** and **12
  identical accepted SDK result signatures** per pair; 38 attempted samples
  and 18 fake tool callbacks. Only temporary paths and generated UUIDs are
  normalized; packet ordering, requests, arguments, public outcome, and text
  are compared, not discarded.
- Per pair, actual output projection/join invocations go **34 → 12**. The corpus
  covers 1 and 6 samples; multiple visible fragments across rows, Unicode,
  empty fragments, whole empty final answer after visible tool turns, normal
  tool use, a length-truncated call that stays unexecuted, late cancellation,
  a refused checkpoint ACK, model failure after a prior answer, and an ACK
  deliberately changing stored text while the actual final provider output
  stays unchanged. Failure paths still return no successful final output.
- An independent installed binding witness repeated all
  **314 normalized frames** per pair for the previous stage: exact coerced
  arguments and raw history, no effects on rejected/cancelled invocations,
  earlier structuredClone improvement unchanged on the archived branch.
- Native test suites passed **57/59/59 per side**, pristine/archive/latest,
  no failures or skips. Target JS is byte-identical to the selected index;
  each package uses the same exact-lock 15,535 pinned Pi dependency files.
  Mutation witness caught first-vs-last assistant, loss of empty text
  fragments and restoration of repeated interim text projections. Node
  24.24.0. No external provider calls, credentials, or full product/Core/GUI
  runs.
