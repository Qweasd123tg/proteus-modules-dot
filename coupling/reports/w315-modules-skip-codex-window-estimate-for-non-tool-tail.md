# W315 · Codex remote compaction: skip a token count that cannot cause a trim

**Ready (Modules only):** `ready.patch`, SHA-256 `6046945b7932bb6387c59de3ce25c928ccbc3683349af9593dd3e34c91344dc6`, based on `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`. Changes one private function; zero public wire, type, callback, quota or limit changes. The stock and patched function are compiled together for the differential tests. Exact-base apply/whitespace check passed.

The remote compaction request and the later base-instructions hook both call this helper. Trimming is possible only when the final message is nonempty and consists entirely of tool results. With a known window, inspect just the first part of the last message. If absent or not a tool result, skip reading the instructions and counting tokens in the entire history. If it is a tool result, use the full previous test and budget. In particular a mixed final message beginning with a tool result does not take the shortcut. No change to final messages, trimming thresholds, generated-ID policy, callback preflight or recorded action. A missing window already returned immediately. This does **not** remove the message clone in the compaction creator.

**Tests on the final patch:** the 59 shipped Codex hook tests plus two probes = **61/61**. The differential probe covers 3,905 combinations: 0–4 messages, user text, empty messages, single/pair tool results, tool+text mixtures, absent/tiny/large limits. It checks fields, which messages/parts get fresh IDs, and compares the full results after mapping only those random IDs across runs. The existing tests also cover remote checkpoints, estimates, images, cancellation and instructions.

Synthetic elapsed time, native Rust preflight only, no mock in the token-estimator hot path. Median of 16 paired blocks (four calls per arm, order alternating):

| History | Base | Patch |
|---|---:|---:|
| 256 JSON-only tool results (~2.5 MiB of raw string data) then user text | 2.016 ms | 50 ns |
| 4,096 short texts then user text | 18.264 µs | 12 ns |
| One fitting tool result | 15 ns | 19 ns |
| One fitting message with 8,192 tool parts | 33.33 µs | 31.85 µs |

The final two controls overlap in range; no claimed gain there. The 50 ns/12 ns fast paths are near the measurement floor, not end-to-end latency. No whole-app PSS, normal desktop duration, full CPU budget or real model traffic was measured. The original candidate inspected the entire last message before measuring the history; the 8,192-part control exposed a redundant scan. The final patch only inspects one tag.

## Rejected alternative: do not replace unchanged Compact with ModelInstructions

A native wire probe used the stock worker and the W314 integrated binary. The stock direct Complete hook is an existing instructions-only control, *not* a patched Compact implementation. In 16 invokes (2 workers × 2 variants × valid / duplicate × modern / legacy), the full-context and instructions-only responses were byte-identical for valid legacy only. On the modern feature the same instructions yielded distinct actions. Full context consistently rejected a duplicated message ID; the instructions-only branch returned a response in both feature modes. This is an observable difference at the component boundary, not a claim that normal Core input contains duplicate IDs. Core `8277b78dae7aa59ea5f94797fba973521fb0a6be` records the actual accepted response in the trace; matching final instructions is not enough to promise identical analysis. The Contracts validator, Core execution_hooks and journal trace blobs match the W314 baseline revision. No such switch or weakening is in the patch.

Evidence: `ready.patch`, `native.log`, `probe.rs`, `prepare.py`, `compile.py`, `check.py`, `result.json`. From the existing bench checkout, prepare and compile run only a small targeted hook test binary against the cached dependency fingerprints; check.py reuses already built worker executables. No upstream checkout was altered or published.
