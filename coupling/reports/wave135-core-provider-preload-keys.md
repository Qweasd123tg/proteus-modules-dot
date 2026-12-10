# Local config reads: preload unique providers without cloning each alias's name

Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`, dedup baseline Dot `b286bd18c31bf787c3393327bce65f7c2938cc7b`. Only `crates/proteus-core/src/app_server/config_summary.rs` changes.

`GET /config/local` used to clone one provider string per configured alias, construct an owned sorted set and drop the duplicates on the async executor. The blocking job already owns an immutable runtime snapshot from the same epoch. It now borrows the provider names directly from that snapshot, inserts them into a borrowed sorted set, and runs the existing preload once per distinct provider in the same order. Only the optional active session provider must be captured separately: it is not necessarily among the configured aliases. The read still waits for the existing job; this is not a new background task or a new cache. No changes to catalog freshness, file format, provider requests, model selection, authorization, or the HTTP response schema.

## Targeted native checks

Compiled stock and candidate separately, checking non-fresh Cargo test artifacts from the exact source directories, `cargo +1.95.0 test --frozen -j1 -p proteus-core --lib --no-run`. Local reference and session-storage workers only, no external provider or network. Both native suites exercised the actual product code:
- 3 configured/active/inactive grouping cases and 2 config-summary cases;
- HTTP router: local config remains readable while the synthetic external catalog is waiting;
- real picker with two local fixtures offering the same model ID, and a session switch.

## Isolated Rust differential

`python3 verify-preloads.py CORE_GIT ready.patch [rustc]` extracts both production preload blocks and compares the ordered sequence of call arguments against an independent sort/dedup oracle. A synchronous callback replaces the blocking-task scheduler and a recording callback replaces the file preload, specifically to isolate selection/ownership and allocations. It includes empty sets/strings, repeated aliases, casing, Unicode, missing active selection, and active provider outside the config.

All 27,342 combinations preserved the full sequence exactly. Smoke allocation fixtures below use a counting callback with no allocations and a distinct session-selected provider.

| Configured aliases / physical providers | Preload calls in fixture per variant | Alloc/realloc calls, before → after | Cumulative requested bytes, before → after |
| ---: | ---: | ---: | ---: |
| 0 / 0 | 1 | 2 → 2 | 296 → 208 |
| 4 / 4 | 5 | 7 → 2 | 456 → 208 |
| 64 / 4 | 5 | 67 → 2 | 2,856 → 208 |
| 4,096 / 4 | 5 | 4,100 → 2 | 262,440 → 208 |
| 4,096 / 4,096 | 4,097 | 4,474 → 526 | 381,506 → 106,672 |

The measured drop is for preparation of this call list only. No whole-app RAM, GUI/FPS, startup, end-to-end speed, real external catalog, or full suite measurements. No claim that the number of preloads decreased.

Targeted native checks: 7/7 on stock and 7/7 on patched Core. `git diff --check` passed.
