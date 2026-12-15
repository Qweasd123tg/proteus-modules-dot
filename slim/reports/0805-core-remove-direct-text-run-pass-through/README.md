# ARCH170 Core: remove the private text-completion hop

Delete `AgentRuntime::run_completion`. It did nothing except convert
`String` and await `run_input_completion`, and the only caller was
`run_with_cancellation`. That public text entry now moves the same text and
token into the existing typed runtime owner and unwraps the same completion.
There is no replacement forwarding layer. `run` and the public typed
`run_input` stay as before. One product file, +3/-9.

The typed owner still acquires the same run lock, reserves with the same
default options, validates recovery, settles or hands off follow-ups, and
releases the same gate/drafts. No first-event producer moves, no policy or
permission or cancellation semantics are added, and there is no change to
HTTP/stdio admission, queue behavior, event publication or public API.
The affected route is the direct text runtime API, not the HTTP's separate
queued-send route. `references.log` shows the old declaration and sole
reference and verifies zero occurrences in the patched Core crate tree.

## Exact git proof

Dot `3fd0a2e8b59c26776d4c613ac2dd6037bf4ec55e` (#0804).
15 forward/reverse matrix pairs, including clean/historical, intermediates
and current routes. Same patch commutes with the prior compatible series in
each checked pair. All operations use a temporary alternate Git index and
object directory. `current-check.log` and `current-plus-check.log` are
independent root-checker receipts.

| Core source | Before tree | After tree |
|---|---|---|
| Current `84edadd2594edb8c043111269c882931aab0c52e` | `b34fdc534e88db5739a59c2861c932fec6edd761` | `e832be6ee96735177e8328a0d5714da4fc100ae7` |
| Current plus #0799 | `34741fc672b93725d251c62f96a338891896b463` | `0e02a09c75bb9e89593e5e21ba6e75f49e603eea` |
| Historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `e04467856dcf1a3d3f14f801b66b98bfb6dce2d6` |
| Historical full compatible 65-change Core series through #0804 | `466d7c2a0f4aabea789e2f93e96738cd33e261d3` | `9d70e529bf7e101ef9b99cd6bbb94f78b6f9ea5f` |

No #0631. Independently maintained hook/profile/catalog fixups are covered
at the compatible earlier 64-change base; those older hook-fixup hunks
conflict with #0799's TOML guard context and are not forced into the full
65-change series. Core's current revision already contains its integrated
hook filter handling. Relevant native excerpt bytes are verified identical
at all tested Git pins on each side.

## Native differential

Rust 1.100.1 with warnings denied, using cached dependencies. Builds the
actual text and typed entry methods, locked reservation method,
reservation chain and settlement classification, completion type and drop
field order, input and run-option DTOs and cancellation token. The model,
persistence, steering internals and event sink are deterministic fixtures;
the harness records entering the turn owner, not actual AppServer events.
Uses real Tokio locks, task abort and wake-up.

Two run orders, each side tested with 170 entry cases and 12 abort repeats.
Covered text allocation identity including empty/Unicode inputs, typed
inputs with image metadata, default run options, busy run lock,
before-admission and in-flight cancellation, cancellation after replies,
dropped futures, queued/error returns, recovery/model/settlement failures,
typed timeout, follow-up binding, and gate/draft drop order. All returned
errors, outputs and ordered traces matched, SHA-256
`76a42b5a648f5f578cd43dc734ff8c38c75bde861b0777c9c4e522a4d030af4e`.
All 7 existing kernel cancellation tests passed per variant and run order.
Witnesses replacing the received token and cloning the passed String
were both rejected.

Reproduce with `python3 -B verify.py`, `./run.sh stock chosen` and
`./run.sh chosen stock negative-token negative-owner` on the pinned
workspace. No whole runtime build, live model/storage, HTTP/stdio, process
event or performance claim. No remote writes; only scoped temporary
artifacts removed.
