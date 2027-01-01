# Native Mermaid A/B capture harness — test-only source candidate

**Status: source-reviewed only; native compile and run HOLD.** No product or numbered optimization.

Base 27ce6da4fce8441bf6b4a56fea8926b9773da2f7; only `packages/cli-rs/crates/mermaid/tests/all/markdown.rs`. Exact preimage dfc34a18682286e04a02a2ef1c7346fb005b5d00, postimage ef6fcd55c689796c572b17966eb2f2d1a208bf96, four hunks strict forward/reverse, patch 5132 bytes SHA-256 `9596f92598c0ad499e1abb535f21e225a22a0750a5d53d785d9631f9070fa41d`.

Existing drag before/after and final partial resize/direct captures use the same already-executed render calls (no extra render); stock Markdown capture is same Fixture used by existing 348 TS difference assertion, unchanged failure route. Existing streaming fallback assertion unchanged. New stock corpus shapes use actual renderer() / Fences / Reader / Markdown CodeBlockRenderers + TestApp, existing pinned corpus only. Direct render at recorded120 asserts stock source is diagram; the narrow host capture may legitimately fold/fallback and must compare A/B exact. New output only length-framed stdout, fixed labels, 256KiB per fixture. No file paths or dynamic output destinations newly added; existing stock test failure writer unchanged and only original behavior. No app source changes, no dependency/pin changes.

## Apply and run

Apply exact test-only patch to all clean matching A/B checkouts, including baseline. Verify exact path preimage and resulting blob. Product alternatives separately: A base; B count-only #3265, or standalone plain #3267, or #3269, or exact count-first stack where explicitly desired. Keep dependencies/locks. From packages/cli-rs, CARGO_BUILD_JOBS=1 cargo test --offline --locked -j 1 -p opencode-mermaid --test all -- --list; verify all five markdown module tests are registered including dot_mermaid_ab_capture_stock_flowcharts. Then CARGO_BUILD_JOBS=1 cargo test --offline --locked -j 1 -p opencode-mermaid --test all markdown:: -- --nocapture --test-threads=1. Capture stdout separately per checkout with user-side standard tooling and fail if nonzero exit, missing/duplicate labels or malformed lengths; original TS 348 check still required. Run existing lib, oracle/limits separately as specified in #3267 NATIVE-AB-GATE. No performance claims: capture serialization adds deliberate test-only work; native CPU timing separate. Current native graph unavailable, do not fetch replacements or retry restricted workflow.

## Capture contract

Line start DOT_MERMAID_CAPTURE_BEGIN <fixed-label> <decimal UTF8 byte count> LF, exactly announced JSON bytes including final LF, then DOT_MERMAID_CAPTURE_END <same-label> LF. Ignore libtest text outside markers; bounded input max 256KiB each. Reject duplicate labels, unknown labels, mismatched lengths/trailers, incomplete roster or nonzero test status. Compare raw bytes per name across A and B (no normalization), optionally parse same Fixture representation to diagnose exact cells/style dimensions; 11 fixed records, all must match.

Total framed JSON payload limit 2883584 bytes; expected labels and dimensions:

- `drag-before`: 30×6
- `drag-after`: 30×6
- `stock-markdown`: 80×30
- `partial-resized`: 20×20
- `partial-direct`: 20×20
- `horizontal-ordinary`: 120×30
- `horizontal-narrow`: 30×30
- `vertical-multiline`: 120×30
- `vertical-styled`: 120×30
- `subgroup-endpoint`: 120×30
- `nested-subgroup`: 120×30

The capture uses the actual native Fixture serializer and the pinned oracle corpus (blob 7354177ed6b07e9602a0550427b966b65cd5b9a9); the existing TypeScript 348-difference assertion is preserved. This is bit-for-bit Rust A/B capture evidence, not a time benchmark. No native tests have been executed on the managed stand.
