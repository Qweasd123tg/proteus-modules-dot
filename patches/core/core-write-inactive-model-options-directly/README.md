# Core: write inactive provider model options directly into the ordered response

Owner: Proteus Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`, `crates/proteus-core/src/app_server/model_selection.rs`. Preflight: `python3 list-queue-owners.py core '*model_selection.rs'` returned no owners. Strict `git apply --check --whitespace=error-all` and rustfmt passed. Owner tree unchanged.

## Problem and change

The full config-summary picker enumerates inactive providers. It builds a vector of one unpolled future per provider, then materializes a `Vec<ModelOption>` for each successful route and flattens those vectors into a second option buffer for the response. Move catalog rows or construct configured fallbacks straight into the final inactive list; the input iterator now supplies futures as the bounded pipeline fills. The configured provider grouping still owns all input groups. This does not change the public response shape or process calls.

`BTreeMap` provider order and `buffered(4)` still replay results in input order. The same deadline is captured immediately after grouping, checked before starting each lookup and passed to the same `timeout_at`. Explicit successful empty catalogs stay empty, successful absence uses the originally deduplicated configured models, and lookup errors/timeouts still silently omit the route. Inactive model enumeration still excludes the active provider; provider-local catalog order, duplicate IDs on different routes, hidden metadata and selection rules stay the same. No edits to catalog validation, admission, settings mutation, protocols or permissions.

## Evidence

`./run.sh` links a small native test against the exact Core Cargo dependency fingerprints (including real `proteus_contracts` types and serialization, `futures_util` and Tokio). It compiles the exact before/after source as separate modules; only the registry and unrelated app-config/runtime plumbing are inert harness fixtures. Seven tests pass. The mixed route test confirms an out-of-order completion, maximum four outstanding lookups, successful absence/fallback with alias deduplication, no fallback for an empty catalog, omitted error, hidden metadata, active route skipped, identical row order and exact serialized bytes. The deadline test waits the real six seconds and confirms a timed-out initial route is omitted, later already completed routes are kept, and a fifth route waiting behind the buffer never starts. Two existing model-selection unit cases are exercised each way.

Six synthetic catalogs of 1,500 rows each, prebuilt before metering; one current-thread runtime and before/after measured around the exact inactive picker function, excluding JSON output serialization:

| Metric | Before | After |
|---|---:|---:|
| Allocation + reallocation requests | 9,054 | 9,037 |
| Gross bytes requested (sum of new allocation/reallocation sizes) | 6,445,632 | 3,515,392 |
| Final option vector capacity | 16,384 | 12,000 |
| JSON output | 1,571,923 bytes | byte-identical |

These counts cover only the projected inactive catalog, not live/peak RAM, PSS, provider initialization, overall latency or portable tests. The gross byte difference is about 2.79 MiB in this synthetic example; it includes avoiding all per-provider option arrays and the different reserves for the remaining output vector.

Применение: git am 0001-core-write-inactive-model-options-directly.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 6dbf54872079ffd1e95ce84c81e7f56a4fa4a84c
Дерево: fa73a6792154cfb9d1cf13b300df6db4320926cf
