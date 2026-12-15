# ARCH177 Core: pass the resolved tool arguments to the card

**Scope.** Only the final owned journal display pass, not the live tool runner.
A resolved record used to keep the original JSON tree while cloning it for the
card. The display-owned copy now moves that JSON into the same
`effective_args` field and reuses the existing string/array capacity compactor.
This applies only after the existing root/live and call-visibility checks, and
only if the matching card exists and the existing resolution admits effective
arguments. The borrowed comparison path still clones; denied resolutions and
missing cards never evaluate the provider closure. Call IDs, raw provider
arguments, the original request part of the card, parent linkage, denial
diagnostics, event ordering, and the independent durable record are unchanged.
The final render metrics observer does not read a tool call payload, and the
staged reader records original identity before the final rendering visitor.
No authorization, tool execution, write, retry, or acknowledgement change.

This is one fewer deep materialization, not a line-count cut: **+13/-5 Core
projection, +4/-4 shared helper rename, +6/-3 existing test**. No new runtime
component, state, format, public ABI, or contract field.

## Exact trees (all checked and precisely reverse-checked)

Core current `438d692256c7ba7816752ce707d71127a6ceed73`;
historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d`; Dot pin
`c5424e57746f29c4712c59f6cd5347c53a1f13a2` (through #0843). 22 strict
apply/reverse cases, including:

| Base | Before | After |
|---|---|---|
| Core current | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `dd1e82576e29503485ab6626c8e02e21cb840f07` |
| Current + eight Core patches still pending on that base | `e3ba24ac4f732917de675544fba8ee03011dd534` | `638d5b7a973fa984d25ee8f23a470067c5df8427` |
| Historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `2aff623595053e474869b4f5644bd22a6e8e2ad4` |
| Historical full 72 prior Core changes | `8081451e8079c20b13dac14ee03ff5de1fd01dce` | `fed1ee4ac7ff7edf5507b515cefdb1703d58ed0f` |

Pending current order: #0799, #0805, #0811, #0817, #0822, #0827, #0833, #0839.
The separate legacy fixup combo is only checked at the compatible #0793
foundation. #0631 is excluded. Each cited old Dot patch is content-checked
against the pinned Git object. Neither a checkout nor a remote was written.

## Native proof

Rust 1.100.1, pinned serde/serde_json and uuid; the actual borrowed/final
tool-call match arms, their actual visibility predicates, resolution operator,
tool-card indexes, rendering helpers, turn metrics observer, and the actual
operation-owner, tool-call phase, result, and transcript serde types run in a
small driver. The driver models surrounding records, timestamps and storage
admission; it re-decodes each tool-call fixture through the real serde type
before the owned and borrowed renderers run. No full Cargo/Core build or
running HTTP, GUI, storage worker, real tools/providers, or cancellation
protocol was exercised. All other journal/metrics/render code, history read
model and journal source code are unchanged except the compactor's private
name, checked against each before/after tree.

Per side/base: 4,096 exact row-list matches against the independent borrowed
renderer, including 256 admitted effective-argument cases and 640 displayed
denials. The driver exercises repeated requests, child and unresolved scope,
live filtering, absent/reset card, latest hosted collision, null and ordered
nested JSON, tight and spare array/string capacity, and parent IDs/dates.
Preserved exact output digest:
`8721d7fdcce5e8c6dee0a987207c38829627323d9e66abbea979fc78f1ac14fa`.
The extracted existing test exercises collision and stale indexes and adds
two witnesses that denied or missing-card callbacks are not called.
Negative controls corrupting argument data and skipping the live-turn gate
must fail the independent wire oracle.

Across the 256 admitted fixtures, **allocator requests on that render phase
4,480 → 1,548; requested bytes 827,136 → 193,384 (−633,752 B / −76.6%)**.
224 non-null values moved rather than being left behind in their donor;
retained requested bytes at the end of that phase matched each individual
fixture under the System allocator. These are synthetic allocation counters,
not disk throughput, whole-app RSS/PSS, or a memory/speed guarantee.

Proof: `verify.py`/`trees.log`, `run.sh`/`probe.rs`,
`native-reverse.log` (all eight base/variant runs and both negatives). The test driver compiles only
these extracts and writes binaries transiently under /tmp.
