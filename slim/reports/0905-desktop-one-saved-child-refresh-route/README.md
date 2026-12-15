# Desktop: one retained-document refresh route for saved children

**ARCH187 / proposed #0905.** Updating children from a parent's history and updating a child from a status event used separate copies of the retained-document scan, scope and visibility checks, and view mutation. Both now call one private `Workspace::refresh_subagent_targets`, passing their existing selection/projection policies. **One product file, +22/−23 lines, −27 source bytes.** The benefit is one owner of document refresh routing, not fewer visits or reads.

Parent matching (or workspace owner only under force), direct lifecycle child IDs and typed fallback, and activity updates by session path remain distinct. A matching parent result can still intentionally supply no source and no new thread ID. Binding a newly discovered child precedes applying its source, and a status-only event supplies no child (the existing binder is a no-op for `None`). Exact durable identity checks and status precedence are unchanged. A retained parked document still updates its state without becoming visible, even if the active window uses the same document key. Settings overlay still suppresses visibility, and hidden dirty children still are not scheduled for history by this callback. Read-only targets, public layout primitives and renderer, command routing, snapshots, ACKs, and drafts are untouched.

## Exact application / rollback

- Current Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → b14caf6d3571e3a7f299b5e6467327fa4694a7d9`.
- Historical clean `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → 9dfb511358987389a0992d5abf5787b48cd5b140`.
- Dot `b86a0f1a0b88d3743397aaa07c502e7b1e163be6` through #0903: 105 applicable Desktop entries replayed with exact tree checks and reversed. `a899f97d311fd703d89c269e34da3f8a5f556385 → 92c3e18f48405c606f056784852e98c5f69b7c3b`.
- Single patch, strict forward/reverse and exact rollback in all cases; optional R18 commutes (both `6b8ee86ae64b8bcd1558be01e478e52bc1fcb921`). No remote writes.
- SHA-256 `7d699eb331b80458fae93d3fc141c8df6bb6d562099ddc64c114822047043d2c`.

## Focused Rust evidence

**4 tests per tree × 6 before/after trees**. **5,120 deterministic differential traces per tree**, identical SHA-256 `1b581af48a444a0423e8ae040166e0eef8199d9f010336d9c121f357e168f852`. Uses actual saved-child routing, state/visibility/metadata excerpts, native `proteus-tabs` crate from the corresponding verified source tree, and typed Core session/transcript DTOs (warm `ef797c48`; `app_protocol/{session,transcript}.rs` exactly match `438d6922`). Cases include hidden/parked documents, same document key on different entities, scoped status and owner force, stale UUID with same path, task acknowledgement vs final lifecycle, and current child binding at the scheduling boundary. Nine compiling variations detected by tests or the differential.

Typed headless entity/update/transport fixture; recorded history scheduler **calls**, not real reads/HTTP. No GPUI window, network requests, server or runtime benchmark. Existing native Desktop tests not run. For the configurable fixture, `bash run.sh SOURCE [SOURCE ...]` accepts Desktop checkouts and `PROTEUS_RUST_ENV` / `PROTEUS_TEST_RLIB_ROOT` specify Rust and warmed dependency directories. `bash mutate.sh PATCHED_SOURCE` runs local disposable negative fixtures.
