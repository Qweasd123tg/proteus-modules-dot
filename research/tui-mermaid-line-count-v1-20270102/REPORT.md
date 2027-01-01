# Proteus TUI Mermaid — direct display line count (V1)

**Status: isolated phase GO; native integration HOLD; no accepted DOT number.** The candidate removes unnecessary label construction from five geometry calculations. It changes no rendered text or style contract, no plugin interface, no agent/tool behavior, no filesystem access, and no runtime boundaries.

## Source identity and patch

Repository: Proteus-harness/Proteus-tui  
Base SHA: `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`  
Applicable `packages/cli-rs/AGENTS.md` Git blob: `e70a46b3e8907b472a6594868efb447192146d12`.

| Exact changed path | Original Git blob |
|---|---|
| `packages/cli-rs/crates/mermaid/src/core/text.rs` | `637891f4838cf29da42878106d72819bad1e53b6` |
| `packages/cli-rs/crates/mermaid/src/flowchart/layout.rs` | `0ddab484b6060e49f4ef6293f8f8124a40bad316` |
| `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs` | `53b40185aa294439cb144787f781fd83769e3791` |

Independent candidate diff: 4,596 bytes, 8 hunks, SHA-256 `17679064f88f20d21f9870f234796d24b77996b601bb55ed290945b6e96b19f3`. Original Git blob identities and strict forward/reverse source application verified. No dependency or pin changes.

The original count performed `split_lines(label).len()`: the existing BR regex split is followed by whitespace trimming, emphasis capture processing, construction of styled run strings, concatenation into line strings, and disposal of all those strings and runs once their count is taken. The candidate only counts the exact same existing split:

```rust
pub(crate) fn line_count(value: &str) -> usize {
    BREAK.split(value).count()
}
```

Each original split segment produces exactly one TextLine and subsequently one String regardless of contents, so this is exact even for empty input (one), adjacent or trailing BR (empty segments), mixed case, Unicode whitespace and malformed emphasis. Four count-only uses in `flowchart/layout.rs` (base lines 349, 370, 375, 1238) and one `label_height` in `flowchart/routing.rs` (base line 175) change. Existing empty-label, vertical/horizontal and min/max logic is retained; in particular the routing helper still returns zero for an explicitly empty label. All callers requiring actual line strings or styled runs retain their old implementation. The separate idea of changing text-only line materialization is not part of this candidate.

## Applicability

The stock Mermaid fenced renderer already retains an unchanged code/width/palette view. Actual source, palette, or effective width changes trigger new layout; effective width is capped at 120 columns. Flowchart parser line cap is 10,000 bytes; canvas cap is 250,000 cells. A 64-edge labeled diagram with four approximately 40-column rows per edge is a plausible larger visual scenario, not a verified native rendered graph; 256 labels are a deliberately larger synthetic stress case. Each fixture label is within the source line cap. Neither the count helper nor this fixture asserts whether a particular full graph meets the layout/routing/rendering budget.

The isolated fixture executes the actual old and new helper source using the exact locked regex implementation, not a replacement parser or handwritten matcher. This is a measurement of one count-only operation, not the complete renderer, TUI, or startup. The five geometry uses suggest repeated savings during layout, but the frequency and whole-render contribution have not been measured. Empty-edge guards remain intact.

## Reproducibility

Pinned Rust/Cargo 1.100.1, release build of two independently linked fixture binaries in one isolated package with one exact default-regex graph. Workspace lock blob `46fdecb3d006924ea0fcb45959d1f5a05b46bff5`; workspace manifest blob `1ab635c66422a2c434967a25292ae69d807a3d1b`; Mermaid manifest blob `730cc8a070e03a4b064898c4a10ba88c6497785a`. Registry archives and index checksums/version entries for regex 1.13.1, regex-automata 0.4.18, regex-syntax 0.8.11, aho-corasick 1.1.5, memchr 2.8.3 checked against lock; no substitute dependency, staged offline build succeeded. The native development dependency graph is a separate, unresolved gate.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Exact old source extraction | 1,956 | `2930cdfbee65bcff18d9decf8fcb97350d3790ff771002404f14537ffe5fcb52` |
| Exact candidate extraction | 2,108 | `0f86ffa6409bfef25773d764740b5550cd7926008a3bad994341c15bc6d1ca2f` |
| Fixture Cargo.toml | 245 | `4622ab94e53887274c4649224e5b4786cef317f73914bd8033a72d1ffac6276b` |
| Fixture Cargo.lock | 1,349 | `842e8588f1b95e62065aee1a32e71bd7650df74b66ba245d80c3e38ed6c39faf` |
| Fixture common.rs | 7,580 | `00fc2caf22c5b1126dad3e18205544743cb0deb411519e9751e472b4e7b6aa7f` |
| Fixture timing.rs | 355 | `d2afa4d779b10ab549298f64f56962f0e6c6c40fab392105ca4c11efcd1c77f1` |
| Fixture counting.rs | 2,848 | `43b6c5501b2895ad168409a691578fd4fd3d136eb0c0099ebf3c913f8b2ce6d9` |
| Build argv | 227 | `b608254d58a0bb1f29c3b5a266b781b4826241fe0dd28d6704b171d87dcc328b` |
| Build stderr (normal build progress) | 351 | `22c2ef2ff60453aa91f9a5b2ceb49bb064f08748adbfbc2879d49f7aa1d79a3e` |
| Timing ELF (System allocator) | 2,846,576 | `4d92e6c59d169778de1d27c033536744996024c8213675ac23b3afd8cfdcb81c` |
| Counting ELF (fixture-only allocator instrumentation) | 2,842,160 | `3314e5f248703f4a0c23411f1debb2233c14c896a6c2bad857fb9c081e2c0653` |
| Each verify stdout (byte-identical) | 420 | `cbf403e07eb258fe1adf1ece9ccf2fcc3818cc767faec00e1d91b0526c6efd8a` |
| Frozen V1.1 runner source | 17,759 | `14f3870727a66bce216036a1f10329057f0809fde9484efe927ae72dbac2fea8` |
| Timing raw stdout | 71,696 | `30fed951c633856c390eb799c9f42f4a983a82a526996f87599cb2f934880610` |
| Counting raw stdout | 21,779 | `0072e556be5e95524143b192881ec1db289303944cb0b82761bc649e96ac02ac` |

Build stdout and each verify/timing/counting stderr empty, SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. Both verify processes exited successfully; 10 known expected literal counts, 6,859 composed exact regex parity cases, 13 case roster/count/repetition checks. Both bounded timing/counting executions exited successfully on CPU 5. All 351 timing and 104 allocation records independently checked for exact ordered schema, expected result/sums, trial/position identities, clock/allocation invariants and final COMPLETE marker.

## Timing (isolated helper, System allocator)

Each case has nine balanced independent A0/A1/B triples. A0 and A1 are separate invocations of identical old implementation. Both regex paths warmed before timing. CPU is actual child-process CPU time around the timed exchange (small handshake overhead included); wall is the fixture's inner-loop duration. Median A means the median of A0/A1 pair means; paired change is the median of the nine B / pair-mean(A) changes, not the ratio of the two displayed marginal medians. A/A spread is the median absolute difference between the two As relative to their mean. “Outside” means B faster than both / slower than both.

| Scenario | CPU A→B ns/batch | CPU paired | CPU A/A | CPU outside | Wall A→B ns/batch | Wall paired | Wall A/A | Wall outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| empty_batch | 2.8→2.6 | −5.67% | 29.14% | 3/2 | 2.7→2.4 | −5.93% | 29.26% | 3/2 |
| empty_label | 117.5→19.4 | −82.97% | 12.77% | 9/0 | 116.5→18.6 | −83.86% | 13.01% | 9/0 |
| plain_short | 264.1→70.1 | −72.72% | 19.28% | 9/0 | 263.7→69.0 | −72.93% | 19.55% | 9/0 |
| styled_short | 747.0→111.6 | −83.78% | 15.03% | 9/0 | 744.4→110.0 | −83.94% | 15.37% | 9/0 |
| two_lines | 521.6→176.9 | −70.36% | 19.74% | 9/0 | 520.1→174.7 | −70.44% | 19.59% | 9/0 |
| unicode_short | 869.1→121.6 | −86.52% | 13.76% | 9/0 | 866.2→119.9 | −86.70% | 13.81% | 9/0 |
| malformed_short | 1083.0→162.1 | −83.96% | 19.49% | 9/0 | 1080.1→160.4 | −84.10% | 20.57% | 9/0 |
| plain_64 | 68398.2→17126.2 | −74.96% | 16.21% | 9/0 | 68182.4→16904.1 | −75.21% | 15.78% | 9/0 |
| styled_64 | 198980.0→22411.2 | −88.81% | 4.24% | 9/0 | 198241.8→21970.8 | −88.98% | 4.21% | 9/0 |
| styled_256 | 698140.6→87385.0 | −87.03% | 11.92% | 9/0 | 689426.5→85390.9 | −87.28% | 14.03% | 9/0 |
| dense_256 | 211390.8→24194.7 | −88.25% | 8.28% | 9/0 | 210829.4→23868.8 | −88.15% | 8.07% | 9/0 |
| long_plain | 803.0→237.2 | −67.72% | 43.85% | 9/0 | 772.4→210.2 | −69.58% | 44.90% | 9/0 |
| long_styled | 1648.1→278.7 | −73.17% | 19.40% | 9/0 | 1562.2→249.4 | −74.93% | 12.19% | 9/0 |

All twelve nonempty batches show B below both As on CPU and wall in all nine trials. The no-label control has no actual count call and is noisy: CPU paired wins 7/9, wall 6/9, ranges −26.3% to +151.0% and −26.0% to +163.4% respectively; do not claim an empty-batch gain. Long plain A/A spread is high, but B is below both controls in every trial. The strict per-case ordinary gate found no stable material adverse scenario. This phase is not a native rendering benchmark.

## Requested allocation accounting (separate Counting ELF)

Four independent AB/BA-balanced pairs per case; all four reproduce the exact same values shown in every column. Both regex paths warmed before activating fixture-only allocation counters. Count includes successful allocation/zeroed allocation/reallocation; requested bytes are cumulative request size, not resident memory. Extra peak is maximum logical live requested bytes above prepared baseline, not system allocation peak during realloc. Neither RSS nor PSS measured. Both arms return exactly to their prepared baseline after every batch/pair; A and B baselines are equal within each scenario.

| Scenario | A/B requests | A/B requested bytes | A/B extra peak bytes | A=B baseline bytes |
|---|---:|---:|---:|---:|
| empty_batch | 0→0 | 0→0 | 0→0 | 768 |
| empty_label | 2→0 | 240→0 | 192→0 | 45,668 |
| plain_short | 5→0 | 386→0 | 338→0 | 45,809 |
| styled_short | 9→0 | 484→0 | 338→0 | 60,419 |
| two_lines | 9→0 | 575→0 | 479→0 | 53,463 |
| unicode_short | 13→0 | 667→0 | 473→0 | 66,951 |
| malformed_short | 11→0 | 556→0 | 360→0 | 61,133 |
| plain_64 | 1,088→0 | 77,312→0 | 1,016→0 | 66,089 |
| styled_64 | 2,112→0 | 102,400→0 | 1,074→0 | 81,232 |
| styled_256 | 8,448→0 | 409,600→0 | 1,074→0 | 124,625 |
| dense_256 | 2,055→0 | 96,832→0 | 47,449→0 | 73,932 |
| long_plain | 5→0 | 18,368→0 | 18,320→0 | 54,799 |
| long_styled | 9→0 | 18,266→0 | 18,120→0 | 78,208 |

Large cumulative allocation reductions are not retained memory reductions. For example 409,600 fewer requested bytes across 256 labels (~400 KiB) does not imply 400 KiB lower peak; only 1,074 fewer peak requested bytes were measured in that case. Dense 256 lines remove 47,449 peak requested bytes (~46.3 KiB), still only in this helper.

## Remaining gate and device test recipe

Native Mermaid product/development graph remains unavailable in the phase environment. The unchanged workspace lock contains the native path through opencode-plugin-abi, serde 1.0.229, serde_derive 1.0.229, syn 3.0.9; the exact syn archive was previously unavailable. Native dev graph also includes opencode-ui, opentui 0.9.15/opentui-sys 0.9.15, tree-sitter grammars including pinned tree-sitter-hcl Git revision fad991865fee927dd1de5e172fb3f08ac674d914. No repeated archive fetch, substitute dependency or pin change.

For a complete native check on an already provisioned exact checkout:

1. Confirm base SHA and three Git blobs. Apply the independent diff to a clean separate candidate checkout; check exact patch identity and no other paths.
2. From `packages/cli-rs`, with the project's pinned toolchain and locked offline dependencies available, use `CARGO_BUILD_JOBS=1 cargo test --locked --offline -p opencode-mermaid --lib` and `CARGO_BUILD_JOBS=1 cargo test --locked --offline -p opencode-mermaid --test all`. This includes the new source count parity test, existing parser/drawing tests and integration modules limits/markdown/oracle. Do not alter dependency pins to obtain a pass.
3. Compare exact baseline/candidate diagram rows, spans/colors/styles and dimensions for ordinary, Unicode, malformed/streamed prefixes, empty/trailing/adjacent BR, vertical labeled edges and subgraphs, horizontal controls and width changes. Check existing plugin lifecycle tests `removed_diagrams_leave_no_kinds` and `bare_header_does_not_draw`; native renderer reflow and parity should still agree.
4. If a larger native diagram renders within its existing limits, profile actual count call contribution and full render CPU/wall before claiming a TUI speedup. Do not extrapolate the isolated 68–89% CPU reduction to the full application.

The product candidate is independent and has no new persistent state or runtime API, but its native gate remains HOLD. Do not assign an accepted number until native equivalence is verified. No new test rerun or publication was performed for this report.
