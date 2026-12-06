# P4 / E2d20: Serve confirmed saved history on the protected read-only API

The private, host-selected startup can use the exact E2d19 matched worker
to load confirmed V3 text history. It retains the original workspace, saved
alias and full UUID, and binds an immutable read-only projection using the
existing loaded-profile verification. The worker is not chosen by the HTTP
request and the pending or unavailable result never falls back to another chat.

This unifies the private saved-read entry instead of adding a separate private
startup for every revision. The ordinary CLI and default application routing
are untouched. No new permissions, writable session, model, startup
auto-detection, or live Desktop streaming is enabled. Existing older optional
native fixture overlays that name the split launch variants require the
mechanical constructor/mode adaptation if reapplied after this patch.

Core 0001–0002: production `b54c5dba8bfd5b27a1844b3a1fc2cd02d4bb7b93`
to `e0bb902031b9ff4516e89be443b5014dc4ea9393`. Apply optional 0003 after
the E2d19 matched Core witness and 0001–0002 to reach test tree
`446879f45a745980619e1e74fa368f889d928119`. Modules production is unchanged
from E2d19; exact non-test worker tree `7b7d61590eaec88917da0a789580a2dd8cbef819`.

Two separate native Core processes restored the synthesized, confirmed V3
sessions through the exact Modules worker on original JSONL and SQLite donors.
Each served two identical passes across bootstrap, sessions, reattach with exact
alias/UUID, history and conversation. All twenty protected calls matched the
independent eight-message oracle. The tokenless request and unrelated sibling
did not expose data. The controllers issued no sends. Durable bytes/inodes
remained unchanged; existing diagnostic lock metadata may be updated.

Three earlier Core read-only/profile assembly regressions passed. This is a
private protected HTTP fixture with a pre-admitted host descriptor, not a
whole-app restart, ordinary GUI launch, writable cutover or performance run.
