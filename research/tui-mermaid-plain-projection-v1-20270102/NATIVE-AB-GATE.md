# Native Mermaid A/B gate (shared by count-only #3265 and plain-text projection)

Status: native gate not executed. The isolated helper measurements do not establish full renderer parity or speed.

Use clean matched checkouts of Proteus-tui `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`. Compare baseline with only count-only #3265, then separately with only plain projection; for a combined check apply the explicitly composed count-first delta after #3265. Do not sum isolated speedups. Keep all dependencies pinned. On an already provisioned native machine, from `packages/cli-rs` run one package at a time:

```sh
CARGO_BUILD_JOBS=1 cargo test --offline --locked -j 1 -p opencode-mermaid --lib
CARGO_BUILD_JOBS=1 cargo test --offline --locked -j 1 -p opencode-mermaid --test all -- --test-threads=1
```

Verify nonzero registered tests on both sides. Existing exact baseline `crates/mermaid/tests/all/markdown.rs` blob `dfc34a18682286e04a02a2ef1c7346fb005b5d00` registers the real plugin through the host fence adapter with OpenTUI `TestApp`. It contains streaming fallback, horizontal drag, Markdown screen, and resize tests. The Markdown screen test compares against a TypeScript capture and accepts exactly 348 differing cells from the known margin deviation; a matching count is not an exact Rust A/B result.

In **test-only identical instrumentation on A/B**, always export the existing `Fixture::from_capture(&app.render()).to_json()` into separate, fresh outputs. Compare every serialized cell and style across the two Rust builds, including dimensions. Preserve the TypeScript fixture and its existing margin assertion. In the other native tests, compare the before/after screens for streaming, drag, and resize, and add representative vertical labels/subgraphs, state/timeline labels, horizontal ordinary controls, empty/adjacent/trailing BR, Unicode and malformed/streamed prefixes. Check both ordinary short and larger legal diagrams; record which hit limits rather than manufacturing an equivalence result.

Measure native render CPU/wall outside capture serialization; separate cold render, same-width unchanged-cache repaint, and resize. The pinned native frame helper in `crates/tui/tests/all/perf.rs` already calls `present()` only when needed. It can later support a Mermaid-specific headless local transcript, with actual presented frame counts; the existing Find custom-fence benchmark is not proof of Mermaid layout speed. PTY/emulator presentation latency is separate.

The current managed stand lacks the full pinned OpenTUI/native test graph; do not change pins or use a substitute. Source: [native screen tests](https://github.com/Proteus-harness/Proteus-tui/blob/27ce6da4fce8441bf6b4a56fea8926b9773da2f7/packages/cli-rs/crates/mermaid/tests/all/markdown.rs), [renderer oracle](https://github.com/Proteus-harness/Proteus-tui/blob/27ce6da4fce8441bf6b4a56fea8926b9773da2f7/packages/cli-rs/crates/mermaid/tests/all/oracle.rs), [native frame helper](https://github.com/Proteus-harness/Proteus-tui/blob/27ce6da4fce8441bf6b4a56fea8926b9773da2f7/packages/cli-rs/crates/tui/tests/all/perf.rs#L648-L681). No executed native tests, no accepted number.
