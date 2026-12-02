# Plan: one pass for the history-derived cache key

Base: `Proteus-harness/Proteus-desktop-extensions@c0c9bfae5991936dbab765b518285859a363159b`.

- Remove the second iterator over the resident transcript when recalculating the Plan popup's cache key.
- Traverse backwards once. Hash every user-turn position and find the newest Plan tool in that pass; no older tool payload is inspected after a match. Turn positions are now hashed in reverse order; this value is private and in-memory only.
- Preserve the authoritative compact history endpoint, epoch fast path, cache invalidation inputs, retry behavior and worker/UI protocol. No older tool changes affect the key; relevant user-turn and newest-plan changes still do.

Apply in the Extensions checkout with `git am /path/to/extensions.patch`.

Checked: 20 native tests with Rust 1.95.0; the real Plan worker suite emitted 42 byte-identical protocol frames from two different builds. The worker suite also asserts the compact-history request sequence for session snapshot, an unrelated update and explicit retry. The exact forward and reverse index checks passed. No whole-app speed or memory estimate.
