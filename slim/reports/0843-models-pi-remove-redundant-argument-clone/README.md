# Pi checkpoint binding: one defensive copy instead of two for ordinary arguments

`executionCall` builds the canonical tool arguments sent to Core for the
checkpoint. The pinned Pi validator already clones the arguments before it
coerces or validates them. The adapter no longer makes a second copy first
for a tool with no argument preparer. A tool with `prepareArguments`, notably
native edit, **still receives our private clone** before the SDK validates and
clones its preparation. The preparer can mutate that input, e.g. when turning
an edit list supplied as a JSON string into JS entries.

This does not change validation, resolution, scope, tool admission, original
sampled or raw arguments, the authorized binding, or the requests/ACK/cancel
order. Results of invalid preparations still return the original call for the
normal SDK failure path instead of inventing a valid binding. Evidence covers
the JSON tool-call contract and the actual private Pi tool descriptors, not
arbitrary injected JS method/getter side effects outside that contract. If the
pinned Pi validator changes, its argument-isolation guarantee must be rechecked.

In the locked SDK there is no second `validateToolArguments` fast path (no
AJV / no "no schema" passthrough). Its early `argumentsError` refuses without
returning input; the binding does not send that field. The only successful
path is `getValidator(tool.parameters).parse(structuredClone(toolCall.arguments))`
followed by `result.ok → result.value`. If schema compilation fails first,
it has not read/mutated the arguments and the existing catch returns the
original call. The actual pinned implementation was checked separately:
empty valid schema still clones nested input; missing, null, and boolean
schemas produce the same caught result on both variants.
See `validation-branch.mjs` and `validation-branch.log`.
No claimed app start, time, or RAM savings.

## Apply

One patch on all three verified contexts; no second variant needed.

| Context | Base tree | Patched tree |
| --- | --- | --- |
| Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3` | `11d6db9db6fc6f40210194acf25e5764391cb2c5` | `c0b36367a2096f632b7530aed162111653b9c948` |
| Full historical Modules archive through Dot `c52a5cef1c37631382c747861bc24ac29a746aa6` | `2562d7b1dc618c1152a9a515a3612176ed43c4e0` | `cdf1c73763c0bdfa0276dcae7e22294e62a4dd16` |
| Pristine Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `9858f706a4956dfb38c6ea3ee5b7b8a0a0e47545` |

Strict apply, duplicate-apply rejection, and reverse return the exact trees.
The 164 archive entries include the storage context variants #0829/#0835 and
primary #0831/#0837. Neither of #0838's fixture variants applies on that tree
because earlier archive patches removed its old test files; recorded as
not applicable, not silently applied. `full-stack.tsv` records every
successful replay tree. One file, +3/−2 lines, +86 installed JS bytes, no public
API or lock change.

## Verification

- Actual installed Pi 1.5.2 worker and native implementation on synthetic Codex
  and OpenCode Go profiles: **314 identical normalized JSON-RPC frames
  (412,330 bytes)** per pair. In 16 bindings there were **28 → 20** observed
  native/adapter clone calls. Read coercion, writes, native edit with both
  shorthand and JSON-string edit lists, and accepted acknowledgments preserve
  exact arguments and unchanged sampled history. Invalid arguments and unbound
  names do not execute; two checkpoint refusals and four cancellations at
  model/ACK boundaries have no tool effects. Normalization only replaces
  generated IDs and fixture paths. The selected tool specification came from
  the actual SDK tool list; tool execution was substituted with inert local
  Core callbacks. No credentials, inference or external connection.
- 2,944 direct SDK A/B cases per pair: 2,166 valid, 650 invalid (including
  intentionally throwing preparers), 128 missing tool. Both raw input and
  nested alias isolation preserved even when the accepted output is later
  changed. Observed clone calls 5,376 → 3,584, with 1,792 unchanged-validation
  unprepared invocations saving one copy each. Mutations caught: dropping edit
  protection, bypassing coercion, and restoring the extra ordinary copy.
- All selected case tests passed: 57/59/59 per side (pristine/archive/latest),
  Node 24.24.0. Installed JS bytes match their Git index; each copy uses the
  same exact-lock Pi SDK dependency files (15,535 checked per prefix). No real
  provider/backend service, desktop UI, complete portable or application-level
  performance claims.
