# Core: stop the session roster scan after its last live-only entry

Base: `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dedup: `Qweasd123tg/proteus-modules-dot@7496715b25a51a12ba81f6561905ccff79519680`. This changes the **second roster scan** in `app_server/http/sessions.rs::session_summaries`, not path/store ownership (#0602), timestamp (#0180), preview (#0283) or history encoding (#0398).

A single roster snapshot is joined with stored session summaries. When several stored rows refer to the same live key, they must each receive its activity/preview, but it is still **one** matched key: the existing set already records exactly that. The previous second pass walked every live server and queried the set, including when every live key was already represented. The new pass takes exactly `live.len() - matched_live.len()` unmatched servers in the same iteration order. On an all-matched roster it never touches a key a second time; after the last unmatched key it cannot miss a live-only row. The cap precedes ordinary workspace/fresh-draft/availability checks, so excluded entries correctly count as visited. No workspace, activity, session key, canonical-path, storage, membership, sorting or error rule changed.

**Native isolated proof (twice)**: extracted the complete production `session_summaries`, resident-summary and known-live summary assembly from the pinned Git object; applied the actual patch, also after the source half of #0602, then compiled all three against the real `proteus-contracts` wire types and Tokio executor/mutex/blocking dispatch (Rust 1.95, Linux). The fixture supplies storage, paths and handles with inert reads; membership probes delegate to a real std HashSet. Compared full serialized response bytes or error text **and the order of activity/transcript calls** over **1,440 synthetic catalogs per pass, including 167 transcript errors**, identical standalone and stacked. Coverage: no live sessions through 25, all/none/mixed matches, duplicated stored rows, stored-only and live-only rows, scoped and global lists, hidden empty drafts, absent stores/config, display/cache vs transcript and errors. This is not a real HTTP server, filesystem lookup, session-storage worker, workspace Cargo test or end-to-end benchmark.

Second-pass membership checks with 4,096 synthetic live servers:

| Stored matches | Before | After, run 1 / run 2 |
|---|---:|---:|
| Every live key | 4,096 | 0 / 0 |
| None | 4,096 | 4,096 / 4,096 |
| Half | 4,096 | 4,091 / 4,096 |
| All but one | 4,096 | 638 / 717 |

Partial savings depend on hash-map order, not a new sort. The only deterministic large reduction here is the all-matched case. The initial roster clone, stored lookup/merge, output sorting and serialization remain; numbers above are membership probes, **not time, memory or an HTTP latency reduction**.

Reproduce: extract `coupling/ready/0602-core-borrow-store-for-live-chat-catalog-row.patch` from the Dot base; run `python3 verify-roster.py CORE_GIT READY_PATCH CARGO_ARTIFACT_JSONL RUSTC_1_95 PATCH_0602` using already-built anyhow, serde_json, Tokio and proteus_contracts rlibs. Applies cleanly both standalone and over #0602, plus git diff whitespace and rustfmt 2024 checks.
