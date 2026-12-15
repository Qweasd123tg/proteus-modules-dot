# ARCH198 #0970: one owner for failed-turn history refresh

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`82b9ba50671535ed04dca64cf154ce2d1611b5e8`. Production +14/−20.
Patch SHA-256: `cda29dd1f4fe91970092d3111f2d39360e271311d5e4489e929f3abc196fa770`.

Both failure paths now ask the private SessionState to read committed
progress before locking and reconciling live history. The two reads are
**not** collapsed: delivered steering can need an early refresh, and
settlement can then commit new effects. A test changes the stored rows
between these calls and requires both reads. No-store, no-delivery and
successful outcome skips are preserved. No changes to commit/clear paths,
redaction, permissions, storage requests or public contracts.

Strict forward/reverse checks passed on current Core, current + #0952
and #0964, historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d`,
and that stock with 92 compatible patches. Applying this patch first
or last produced the same respective tree. Both sides' extracted source
fragments match across all four bases. All three changed hunks pass rustfmt.

Narrow Rust 1.100.1 fixture: 16/16 tests per variant (7 existing refresh,
5 existing redaction, 4 differential/ordering cases). Exact two call sites,
new method, reconciliation and redaction code with real canonical message
types and Tokio locks; a controlled stand-in supplies committed history.
768 paired observations (8 row counts × 6 checkpoint shapes × 4 triggers
× 4 storage modes) yielded identical 4,187,824-byte traces, SHA-256
`b1b721e14dc610db72665bb8ada37145f8d69d8e58b0d2f25725bc2858b99739`.
Also exercised cancellation at both waits, changing checkpoints and
redaction failure without partial replacement. Not a whole-runtime,
real-storage, HTTP or performance test.
