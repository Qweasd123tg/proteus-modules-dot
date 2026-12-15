# ARCH197 #0964: fixed-width JSON digest at its owner

Core e853b1a879c19325ff7091003fc92a1fdd5827b0; Dot
f266e1d31911ed674b1a010e11a89590aa5c1999. Return the SHA-256
width at the private JSON digest boundary, remove the profile-watch
config_digest adapter and standalone watcher's repeated width conversion.
Production +7/-15. No change to serialized bytes, JSON write/flush sequence,
package order and boundaries, profile read/retry/publication or slot ownership.
Public hex text and error propagation unchanged. No other source changes.

`python3 -B verify.py` proves both patch orders and exact reversals on
current, current + #0952, historic stock and full 91-patch compatible
archive; see trees.log. Exact extracted source receipts show identical
before fixture files across all trees, and likewise for the after side.
`bash run.sh current-before current-after` compiles both unique variants
using Rust 1.100.1 and fingerprint-pinned warm serde/JSON/Ring. Actual
digest implementation and profile/standalone fingerprint computations
compiled; inert configuration and plugin documents, not the real profile
watcher or registry. 3/3 tests on both sides, including independent
one-shot SHA-256 oracle, binary/hex comparison, package framing, selected
and absent standalone slots, buffer boundaries and serializer refusal.
18 paired exact traces, SHA-256
6fd4ebe08f558b23eb4dbe9f8b3979c87d850e80d9a93ed2e017e4ea97a433f5.
No full Cargo, transport, remote or application performance test.
