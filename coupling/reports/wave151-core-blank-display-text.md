# Core: stop testing a transcript row for whitespace at its first nonblank scalar

Target: `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; deduplicated against Dot `f357f400e46381389aaad7217efd52e9847828e0`. #0556 handles the truncated sidebar title with different trimming rules, #0658 only joins catalog rosters. Neither touches these five predicates.

The durable renderer (borrowed parts, owned single text part and reasoning rows) and the live reasoning completion renderer only need to decide whether a string is **entirely whitespace**. They keep the original string for nonblank rows. Using `trim().is_empty()` also searched backwards through trailing whitespace. `trim_start().is_empty()` proves the same predicate without reading past the first nonblank Unicode scalar. An all-whitespace string still must be read to the end. A present zero-width-space character and any non-whitespace control character are **not** reclassified. No stored text, IDs, timestamps, segment grouping, phase, streaming state, event order or capture behavior changed.

**Tests:** the saved verifier extracts the actual pinned Core durable renderer and its row-index code, the live TurnProgress/text code, production UTF-8 overlap helper and stock tests; compiles before and actual patched sources against the warmed real contracts. The unrelated journal importer is excluded; no HTTP, live agent or tool execution. Two independent native runs, each **38 stock + 38 patched existing tests and 3 additional checks (one timing harness)**, i.e. 79/79. The differential fixture compared serialized complete DTOs across 8,244 durable cases each rendered borrowed and owned, plus 21,984 live text/reasoning states (new/revised/completed/interleaved rows). Separately verified the predicate for all 1,112,064 Unicode scalar values. Source diff whitespace and rustfmt checks passed.

Median per full borrowed one-row projection in two separate local optimized runs (nine interleaved rounds per run). Synthetic results; source text and DTO workloads are identical:

| Input | Baseline | Patched |
|---|---:|---:|
| 87 bytes ordinary visible text | 117 / 124 ns | 121 / 117 ns |
| Visible prefix + 512 KiB ASCII spaces | 462 / 472 µs | 11.1 / 11.3 µs |
| Visible prefix + 128 Ki Unicode U+2003 scalars | 253 / 244 µs | 7.7 / 7.7 µs |
| Large text with no whitespace suffix (524,295 bytes) | 11.1 / 11.9 µs | 11.1 / 11.2 µs |

The pathological long whitespace tail benefits; ordinary short answers show no reliable change. These are not whole-app latency, RSS, GPU or FPS measurements.

Reproduce on a matching warmed Core toolchain: `python3 verify-display.py CORE_GIT READY_PATCH CARGO_ARTIFACT_JSONL RUSTC_1_95`. The fixture reads the exact Git object and applies the patch to a disposable directory. No heavy Cargo build, writes to originals, remote actions or dependency downloads.
