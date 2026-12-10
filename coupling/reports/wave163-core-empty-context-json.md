# Core: skip empty JSON containers when estimating context history

Base: Proteus-harness/Proteus-core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Patch inventory checked at Qweasd123tg/proteus-modules-dot `fdb0e8015ae267211fdeb3b0d859b5cb0a33f070` (no existing ready Core patch for this production file). This is a candidate for Dot, not a change to upstream.

The live/read-model context summary estimates tokens from compact JSON byte lengths. It already treated null metadata specially, but passed empty objects/arrays through serde's counting writer, including the common no-argument tool call `{}`. Use one length helper for message, chunk and result metadata **and** raw tool arguments. Empty `{}` and `[]` are exactly two bytes; null remains four. Non-empty containers, bools, strings, numbers and typed content still use the previous encoder. No tool is invoked and no stored or wire format, token formula, or access rule changes.

## Native checks

- Applied and reverse-checked the patch against the pinned file; `git diff --check` and Rust 1.95.0 rustfmt checks passed.
- Compiled the complete pinned Core context-summary module before/after and Core's exact JSON-counting module against warmed real `proteus_contracts`, `serde` and `serde_json` artifacts. **5/5** tests: 2 stock JSON-counter tests, 82 distinct actual serialized byte lengths, 6,724 two-message histories with byte-identical summary DTOs, and isolated counting-writer call counts. Inputs cover all five roles; metadata at message/chunk/result scope; tool args; null, empty and populated arrays/objects; booleans, signed/unsigned boundaries, numbers, escaped/Unicode text, nested data and empty containers with previously reserved capacity.
- Synthetic 1,024-row fixture, one tool call + result + chunk per row: empty object metadata and args **4,096 → 0** counting-writer invocations; null metadata plus empty args **1,024 → 0**. Four nonempty values per row: 4,096 → 4,096. Null metadata and nonempty args: 1,024 → 1,024.
- Function only, separate optimized build without visit counters; 15 alternating A/B batches, first discarded, 100 projections per timed batch. Median µs per 1,024 rows: all empty objects **70.5 → 29.2**; null metadata/empty args **45.1 → 28.5**; all nonempty 234.0 → 222.3; null metadata/nonempty args 126.7 → 129.4. Do not extrapolate noisy nonempty measurements or these synthetic timings to the app. Cached or compacted history may already have a stored summary and skip this projection entirely.

No workspace-wide tests, storage/HTTP/GUI launch, real session/agent, external service, or app-level PSS/latency measurement.

Replay from the existing stand:

`python3 w163-core/verify-context.py core w163-core/ready.patch w145-core/candidate.jsonl rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc`
