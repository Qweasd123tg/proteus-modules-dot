# DOT #1414 — Modules rg-search: fuse universal-prefix witness into the existing root plan

**Accepted for DOT, independent clean product patch.** Base and current Modules `1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c`; pinned Core contract `6b35ec528b44cf42c3fcd17206ced1f26d0efea5`. Exact patch SHA-256 `6ee5cf99c7d0156bdebd5e8b29c95814ee53555c61b5c3fb57879d4eea952784`, patch-id `086afcb732408f986a71502a139f1817b9779f78`. No dependency on earlier DOT candidates. No app main, pin, lock, runtime contract, permissions, filesystem isolation, rg command, or wire change.

## Why this works

Original lazy root planning already discovers an unconditional literal prefix when a candidate becomes empty after removing repeated leading `./`. Carry that exact witness through the existing early-return path, build the identical rg command from the original query, then clear the first string in the private owned query only when the witnessed OR predicate is unconditional. Existing cache and path reader remain unchanged; suffixes, capacities, root metadata probes, cancellation, errors, security and output order remain unchanged. No extra full pre-pass (the earlier V2 approach was rejected because it regressed ordinary early-root searches). An early unproven root must not inspect or normalize later prefixes. The internal query is consumed and never echoed into history, public results or authorizations.

- `context_provider/rg-search/src/lib.rs`: `0a44fbac49adcb59653746d7ae3431ba78ce8a1a` → `3e3a3cc1efa099b9e2ced8adb155dc7ebc0cd751`
- `context_provider/rg-search/src/tests.rs`: `5ddc7ca5a9e159a419559c16fb7fa771cae00afe` → `00722a77c77bbb6b8a48b92b5ecf0fe73283c232`
- Cargo.lock SHA256 `00961c0075fdbba68eeced88b8c5f331fa6dbc2fe37cff1677bde4bb2df25640` unchanged. Strict forward/reverse independently checked and repeated on hosted native gate.

## Matched local measured phase and ordinary controls

Two complete runs, exact Rust 1.100.1 optimized source-linked System fixture same ELF SHA256 `e3fcb036834014d5284d457f597918e322f260c1384be958e3c14d87e485e32c`; 38 scenarios, 18 balanced A/A+B triples each; 2052 raw timings. Command program/args/cwd and accepted path counts equal in every scenario, repeated ordinary controls retained in full. Independent recomputation verified both raw hashes.

| Phase scenario | Old median | New median | Paired median reduction | Wins |
|---|---:|---:|---:|---:|
| Wide unconditional prefix last, wall | 43.686 ms | 1.557 ms | 96.80% | 18/18 |
| Wide unconditional prefix last, CPU | 42.692 ms | 1.500 ms | 96.81% | 18/18 |
| Dense suffix, wall | 40.643 ms | 2.004 ms | 95.73% | 18/18 |
| Dense suffix, CPU | 40.307 ms | 1.879 ms | 95.67% | 18/18 |

Conditional source operation count with 1000 preceding concrete prefixes and 1000 distinct admitted paths: 1,001,000 prefix predicates → 1000 first-empty predicates. **Both paths still perform the same 1000 root metadata probes and launch the same rg command.** No allocation/PSS or measured user-frequency claim. The measured phase includes root planning, path predicate/cache and query/command disposal, not native rg process, raw JSON/protocol I/O, whole tool, or app. Do not extrapolate 28× to the whole search.

V2’s adverse early bare-root 0/1/20-hit walls were corrected in V3: 19.065→12.702, 16.113→13.254, and 20.471→18.242 µs. The two previously noisy repeated controls resolved on repeat (combined +4.71% within A/A36.34%, and −5.13% with A/A27.28%). Largest ordinary positive paired wall median +5.235% (A/A40.305%, 8/18 wins); no stable material regression was established. CPU measurements on very short controls remain coarse/zero-quantized. This is not proof ordinary speed is identical.

Historical source and full phase evidence (exact same candidate, no new code):
[Phase and source bundle in DOT](https://github.com/Qweasd123tg/proteus-modules-dot/tree/b62d393f777e9c6cc4c4c26353d8cd8c2f434de5/research/architecture-500/candidates/rg-universal-prefix-v3-native-pending).
Raw first SHA `1e66b32cdc8cc42a86f5527ff595a8896b76101a5b3c0bb5d8c180b2249c1bb1`; repeat SHA `f4a6b06bfdd7ff189ee078f24069ae247a81f7cb45a64b9bef9a721033788fa2`. Both independently rechecked, 1026 rows each.

## Fresh native semantic verification — PASS

[Public hosted job 52961534783](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/52961534783), job `163975293781`, push attempt 1, exact isolated workflow commit `5b40fd3b030f649fbb506707eb153b124c9841af`. Ubuntu 24.04.5 standard runner, Rust1.100.1 commit `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`, Python3.12.3, real rg15.2.0 rev e89fff89ac. Clean pinned Modules and Core sources; exact candidate, root tree and pinned Python broker fixture source hashes checked. Fresh Cargo test ELF 57,653,552 B SHA256 `bb47f612a606ec3936b9572169581b3b3921b8d65b9e61faf6522e64416df952`; compiler-artifact `fresh:false` (newly built, not reused), profile test true, package rg-search. Real package build and complete library test with one thread: **40 passed / 0 failed / 1 original explicitly ignored benchmark / 0 filtered (41 registered)**. All five added ordinary/cancellation/path-witness tests, actual rg tool and provider, pinned Python broker, archive and JSON validation passed. Exact final source and lock restored, return codes zero and no guard failure. No cache/artifact upload, no actual user data, no modified upstream branch or sandbox settings.

Native test list SHA `496663dc471a93b7130c78544d3ffceffadaf9b806b51dd0524a2b5f74c38ca4`; stdout `67130f73779a51c1589641f2ef82fd28f209fe4b4f74109e3bd5ed68430d326d`; stderr `f37c7b28cf137b595fae6d7bb5bbcab3f093dea5a780b7b24b38d4708fa6abe2`. Exact reconstructed list/outcomes and raw hashes independently verified. Build-json/stderr guard receipts `2effadc6caa12939b09e9b202f3c533953e382de8faffba131262f2c7ce04fbe` / `eef87b2779263f5a04a66b297039c710d5f4a65cee86de9bd68414ba28ef241e` (full log portions not rehashed; original guard emitted SHA). Native runtime ≈0.80s is functional test duration, not an A/B performance result. Remaining broader checks: real user query prevalence, whole-harness and end-to-end perf in a matched app build. This patch does not claim those measurements.
