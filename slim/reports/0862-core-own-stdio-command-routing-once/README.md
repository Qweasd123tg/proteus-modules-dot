# ARCH180 Core: one stdio common-command classification

The stdio loop no longer repeats the common synchronous command list above the
shared dispatcher. The loop keeps transport-specific handling, including
queued sends, approval and input replies, cancel, shutdown, rotation and worker
release, plus independent background scheduling of execute/remember and idle
admission for model configuration. The common dispatcher explicitly names its
non-common cases, so adding a new SDK request still forces an exhaustive
admission decision. The old result, activity, JSON shape and error ordering
stand. Two files, **+15/−13**; no public type, new product tests, or perf claim.

## HTTP admission is intentionally unchanged

An earlier working variant removed the equivalent HTTP list as well. That
would let a future variant implemented in the shared handler become reachable
from the existing HTTP endpoint without an explicit HTTP dispatch entry. It
was rejected. The final patch leaves the HTTP list, method routing, security
and SDK unchanged **byte for byte**, checked on every base. A future SDK
variant requires a decision in the exhaustive stdio command owner; handling
it there does not admit it to HTTP. HTTP still requires its explicit mapping.

The unchanged ingress matches only **POST /request** for the generic command
body. OPTIONS and GET return by their existing routes, other methods and
unmatched paths do not fall into command dispatch, and bounded strict JSON
parsing precedes that dispatch. Origin, configured token and operations-only
gates run before routing. A missing, duplicate, relative, malformed or
unavailable session still fails before a session command runs. The existing
global shutdown exception is kept separate. The native driver invokes the real
HTTP command handlers and lexical session query parser with an inert session
lookup; wrong-method/path and security boundaries are **source-equality
verified**, not live network tests.

## Reversible application

Core current `438d692256c7ba7816752ce707d71127a6ceed73`; exact Dot
`73981633fd844eadc42c9e85c0a3a6e01a3958de` (through #0861).
There are 13 strict forward/reverse cases, including the first #0563 shared
dispatcher and the full historical 75-change Core stack. Historical stock
`ef797c48ce4b10e39b821d90f50b45593b26ff4d` **cannot** take this patch
before #0563; its earlier split is intentionally left alone. Current pending
order: #0799, #0805, #0811, #0817, #0822, #0827, #0833, #0839, #0844,
#0850 and #0856. #0631 is excluded. Optional legacy fixups were checked only
at their earlier compatible #0793 base.

| Base | Exact before tree | Exact patched tree |
|---|---|---|
| first-shared | `ed8973bd6b699d75474be8561357da9612ea703d` | `298a59bbf10088fc861bd05d0c28d54fe50983c7` |
| archive | `41d81531b22afc509c3ccb4da6ad7e7b750c6dd0` | `f51dd17502ee0c3551ec0347f9dacfaee85abf5a` |
| current | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `9bba16582c26bbede34abcadbb61c0f6c1921fa5` |
| current-pending | `cc7f8b665b44936ff4726c14c312c80fa0e422ef` | `5c86d6bf6fe5d90d01312e79da439b54ae182788` |

## Native evidence

Rust 1.100.1. Per variant on four bases: 316 HTTP/common cases and 31 actual
stdio wire frames; two held operations prove that the stdio reader still
services another request and refuses a conflicting configuration/rotation
while an execute/remember is in flight. Cases cover the exact request enum,
IDs, null versus acknowledgment, accepted/queued/dropped sends, effect traces
on success and refusal, blank/malformed lines, scope/address errors, typed
settings, and explicit HTTP rejection of stdio-only variants. On HTTP,
malformed, duplicate, relative, invalid UTF-8 and absent session locators
reach neither the session lookup nor the command. The prod stdio loop, HTTP
dispatch, stdio DTO, lexical query decoder and reply/queue encoders are native.
Actual tools, model calls, permissions engine, storage, live HTTP ingress and
the event bridge are not exercised; they are inert fixtures or unchanged.

Exact reply/effect digest:
`3fb8af381c8942edcd7a9b0924af5fda5edb4d800d54c92d000c1497e9a2d3e8`.
Negative controls intentionally omit an authorized HTTP dispatch arm or run
execute synchronously; the wire trace oracle or the bounded blocked-command
witness rejects them.

Reproduce: `python3 -B arch180-core/verify.py`; `bash arch180-core/run.sh
current-before current-after first-shared-before first-shared-after
archive-before archive-after current-pending-before current-pending-after
negative-http negative-stdio`.
Positive results: `native-narrow.log`; negative controls: `native-negative.log`.
The unchanged current ingress and SDK source digests are in `unchanged-http-source.sha256`.
Original branches, checkouts and remotes were not written.
