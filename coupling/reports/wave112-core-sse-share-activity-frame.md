# W112 — share session-list activity SSE frames

Core source `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`
(tree `0de6d898279f6699b67db599c2fe49f5099446b2`), Dot cross-check
`0a299512fb1fbd53cf71ddf2b8c8b56a3e67740c`. Adjacent #0107 shares the
activity projection across list polling and events; #0366 releases the
session owner after SSE setup. Neither shares activity wire bytes.

`HttpAppState` already broadcasts one `SessionActivityUpdated` object
to all existing SSE readers. The previous receive branch built a new
JSON/SSE buffer for each recipient even though each consumed the same
object through the same serializer. The first receiver now lazily
initializes one frame in that publication; subsequent readers clone the
immutable ref-counted `Bytes` rather than encode a new frame.

- No request, subscriber, token, permission, resume, or redaction data
  feeds the encoder. This changes neither who receives an activity event
  nor what any recipient receives. Session-specific transcript events
  use their original branch and are not cached by this patch.
- Existing sequence, publication, SSE framing, lag and close handling
  are unchanged. A discarded or unobserved publication still never
  serializes, and a later event is a separate publication even if it
  happens to encode the same JSON.
- The cache is owned by the in-flight event. If a subscriber catches up
  while another lags, its encoded bytes may remain beside the typed
  event until everyone catches up or the existing broadcast ring
  releases the slot. With an immediately draining reader the publication
  can drop immediately after delivery; the normal outgoing frame still
  owns the bytes. Single readers get no serialization-count win and pay
  for the extra inline cell / shared bytes handle. This is not a PSS
  claim.

Patch SHA-256:
`e4b415f8bc2c174fb5c173bd4ccd51059f37aac93032a0e4e85fa5344d852835`.
Forward/reverse against exact base verified via a separate index. Standalone
tree `195441e76c2fd8235a42ed355349d8b1cf35bea3`; in both application orders
with #0366 the tree is `f5e3508648b4c45b153ebe157d3a23466588fca9`.

## Exact native verification

`cargo +1.95.0 test --frozen -j2 -p proteus-core --lib --no-run
--message-format=json` used the isolated manifest and returned
`fresh=false`. ELF SHA-256
`2978959175fb0aa736fa45688a8aed9408936c680e00558f9f3420f121c1d938`.
Five native tests passed: three HTTP/SSE tests and two HTTP session-list
tests (durable/live activity join and stored stale/uncached candidates).
No real model, external connections, user data or desktop PSS measurement.
The stacked tree with #0366 was checked at source/patch level only.

The native broadcast witness has eight existing activity subscriptions.
It counts **one** actual call to the same SSE encoder for all deliveries
(the original receive branch calls it per recipient), verifies raw byte
parity against the original stdio envelope and one shared data pointer.
A second event with identical bytes initializes again with a distinct
buffer. This is serialization-count and ownership evidence, not a
latency estimate or system-memory benchmark.

Logs: `FINAL.tests.log`, `FINAL.adjacent.log`.
