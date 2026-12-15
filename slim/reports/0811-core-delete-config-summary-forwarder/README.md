# ARCH171 Core: remove the config-summary forwarding layer

Remove private async `config_summary_with_catalog`, whose entire job
was `project_config_summary(catalog).await.0`. The two public summary
methods, the HTTP config view with activity, and the existing cached-view
regression now use the existing projection owner directly. No replacement
adapter. The transported summary DTO and separate pending-catalog bit stay
the same; its HTTP command consumer is untouched. Full public reads still
serialize and then rearm retirement. Local reads still do not rearm. The
HTTP view still projects first, performs its existing scope-dependent rearm,
then samples the activity. Authority/session addressing, catalog scopes,
cached fallback, configuration/permission writes and Chat admission are
not changed. Three files, +8/-16 overall.

## Exact git proof

Dot `6d3b2b01b31d246aee3f629dabad13147337ffa7` (#0810). 16 reversible
matrix pairs:

| Core source | Before tree | After tree |
|---|---|---|
| Current `84edadd2594edb8c043111269c882931aab0c52e` | `b34fdc534e88db5739a59c2861c932fec6edd761` | `af3d3740680f1cc8c8df4c94ae00fb0725dd01bf` |
| Current plus #0799 and #0805 | `0e02a09c75bb9e89593e5e21ba6e75f49e603eea` | `9d75c2ee15d946dfa0583191bbc574a474b0e787` |
| Historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `7b0e09fe1afa4a66e247cdd83f8f4a4c3753c41d` |
| Historical full compatible 66-change Core stack through #0810 | `9d70e529bf7e101ef9b99cd6bbb94f78b6f9ea5f` | `4e0bbd934c1b4900cda6379dbb6973f48b8d6578` |

Use normal historical stack order after #0563, which also touches the
surrounding config-summary source. Current with and without pending
Dot changes was also checked by the root's independent alternate-index
checker. The projection owner is verified byte-identical across inputs
and outputs for all the checked trees. No #0631; old optional hook/profile/
catalog fixes are separately checked at their compatible 64-change stack.
`references.log` shows the old declaration and four call sites and then
verifies the declaration and all references are gone under crates.

## Native differential

Rust 1.100.1 with warnings denied and pinned cached dependencies. Compiled
the exact public wrappers, HTTP activity view, extracted call and tuple
destructure from the cached model-switch test, actual plain-text config
rendering, the real summary/activity/settings DTOs and actual Tokio futures.
The catalog projection, worker retirement and activity service below these
callers are modeled fixtures, not a real provider or live HTTP listener;
their sole production owner was left byte-identical.

Both variant orders exercised 672 completed views on each side, including
448 interleavings paused inside projection, rearm or activity, plus 16
dropped pending futures. Checks covered Local/All/Active/Cached, snapshot
capture before a modeled provider change, activity sampled afterwards
where appropriate, catalog-pending and catalogue-error metadata, unknown
setting control passthrough, and exact event order/no late continuation.
All summary JSON and the framed ordered traces matched, SHA-256:

`4c06f11f2c0feedb451113328f7e79c804ccf0e5cf0766b8877fb39fbe38cebb`.

The existing settings DTO test passed on each variant in both orders.
Negative controls substituting All for Local and moving HTTP rearm before
projection both failed the trace oracle. No full Core build or whole
Chat/HTTP/config-save/model run, and no performance or PSS claim.
Reproduce with `python3 -B verify.py`, `./run.sh stock chosen` and
`./run.sh chosen stock negative-scope negative-order`.

## Workspace

No GitHub or external write. Native files were temporary. Separately freed
7,503,872 allocated bytes from eight owned, idle, byte-identical ARCH148
second-run trace/legacy copies. Per-run SHA/probe receipts and full first
outputs remain. `regenerable-cleanup.json` records each original mode,
digest and exact restoration; no active files or other lanes were touched.
