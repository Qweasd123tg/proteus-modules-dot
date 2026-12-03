# Reuse disposable parsed Anthropic streaming fields

The Anthropic streaming translator owns the temporary Value of each SSE event. On content_block_start it copied already-owned reasoning text/signature and tool id/name/initial input into the block, and thinking_delta copied its string before placing it in an outbound event. Move those values directly. Existing byte-buffer append for growing reasoning, streaming/nonstream distinction, Text/DSML handling, error mapping, and terminal canonical call representation remain. Nonempty argument deltas replace initial input and invalid final argument JSON still fails; empty deltas still preserve initial input. No auth/access/admission, upstream/network action, dependency, external contract, or release change.

Tested exact Modules f7e3f0b3b656a3a70816d06605504eb021b2f8bd production adapter source in a narrow native bridge with existing warmed model-pack dependency fingerprints. 22 original stream/error tests plus 1 independent A/B 12-fixture check pass in each variant. The 12 complete ordered translated event sequences match byte-for-byte after normalizing only generated UUIDs in the synthetic fixture (the literal tool identity remains part of the comparison); the run separately retains existing tests for stable message identity. Covers nested, missing/null/scalar, invalid and superseded initial tool inputs, incomplete-stop suppression, reasoning with signature, redacted content, and text filter across marker boundaries. No real API requests or tools, no full model-pack/Portable.

Allocator requests/reallocation-size total inside translate, synthetic repeated Unicode text of 425,984 bytes: reading thinking start 13/853,707 bytes -> 11/427,717; thinking delta 11/1,705,364 -> 10/1,279,380; nested tool start 36/857,855 -> 23/429,788. Scope is one event, includes parser and accumulator; not resident or peak heap, wall time or whole-app RSS. SHA-256 of normalized sequences is identical. Production patch touches stream.rs only, clean applies to the pin and passes rustfmt. Probe is not a product commit.

Применение: git am 0001-anthropic-move-owned-stream-fields.patch
База: f7e3f0b3b656a3a70816d06605504eb021b2f8bd
Коммит: a2ca06c2d2704c6f702bf8ad7fb9e91c8bb4f9a5
Дерево: cade75a27fe005ba06c16b1e5ba40401759891e9
