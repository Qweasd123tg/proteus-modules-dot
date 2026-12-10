# Core: HTTP inspection borrows the published assembly plan

Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`; deduplicated against Dot `5de676274c333d45b99cad29fb19ebaa1d2a717c`. Independent patch. No public method, schema, route selection, permissions, module activation, or runtime composition changes.

`GET /inspect/plan` used the public owned-plan accessor, which deep-clones the published plan under the runtime read lock. That copies its slots, strings, exports, and even catalog entries/active-module map annotated `#[serde(skip)]`. Instead, capture the existing immutable runtime `Arc` under the lock and serialize its plan **after releasing the lock**. This represents the same published epoch if a concurrent reload replaces it. The captured registry is retained until synchronous response encoding finishes, not across a further await. The HTTP body is still allocated as before. The owned accessor remains available to callers that need ownership.

## Native checks

Ran on the base and candidate as separate non-fresh builds of the pinned Core library tests, Rust 1.95.0, `cargo test --frozen -j1 -p proteus-core --lib --no-run`. Ran the native HTTP router with local reference and session-storage workers, no external provider. Same stronger byte-for-byte assertion added to the existing inspection test on both sides: response body equals `serde_json::to_vec` of the plan captured separately via the owned API, in addition to the existing field and skipped-config assertions. Also ran the existing test for missing, unknown and ambiguous session addresses. See results below.

## Isolated native allocation experiment

`python3 verify-plan.py CORE_GIT ready.patch cargo-messages.jsonl [rustc]` compiles the pinned production plan DTO, its real derives, the catalog-entry declaration, and the actual contract types. The serde-skipped `Arc<AppConfig>` alone uses a stand-in payload; it is not serialized or deep-cloned on either path. The fixture compares the stock clone+serialize with borrow+serialize; it is not an HTTP or memory benchmark of the whole application. It asserts that the original and patched route use the corresponding expressions. Across 72 fixtures: equal output bytes or equal serialization errors, including escaped strings, Unicode, and a non-UTF-8 native path on Unix.

| Visible component records | Skipped catalog entries | Body bytes | Allocation/reallocation calls, before → after | Cumulative requested bytes, before → after |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 263 | 6 → 3 | 921 → 896 |
| 32 | 32 | 1,948 | 298 → 5 | 14,597 → 3,968 |
| 32 | 2,048 | 1,948 | 14,410 → 5 | 507,481 → 3,968 |

This affects explicit plan inspection. Startup, chat latency, idle memory/PSS, production-shaped catalog size and contention were not measured. No GUI, full suite, Portable run or provider requests.

Passed before → after: inspection 1/1 → 1/1; addressing 1/1 → 1/1. Both ELF artifacts were actually rebuilt and are distinct. `git diff --check` passed.
