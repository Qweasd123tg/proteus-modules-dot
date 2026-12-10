# Core: one lowercase-digest encoder for model metadata and catalog snapshots

Upstream: `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; searched Dot `architecture/reduce-coupling@deb287816ccbebd4bc6cd678cbf00993f612c8bf`. Applies to fresh upstream and after Dot #0587 (apply check for the latter, not a second full build).

**What changed.** Core already had an exact-capacity lowercase hex encoder for a saved model preference. Move it, unchanged apart from its internal name/visibility, to a small private Core module. The scoped model-configuration binding now uses that same SHA-256/hex function; a provider catalog snapshot filename uses the same encoder directly on its *already hashed* key. Formerly the latter two locations formatted each of 32 bytes into a temporary String and collected them. The profile and app adapter have no dependency on each other, no new package/dependency or public API. Digest algorithm, preimage serialization, file prefix, suffix, XDG/home selection, cache semantics, and selection/admission rules are unchanged. No migration or version bump.

**Real target tests.** Rust 1.95.0; build and test stock, then apply the patch to the same source tree, rebuild, and retest using `cargo test --frozen -j1 -p proteus-core --lib --no-run` and run the matching ELF with the local JSONL/session-storage and reference module fixtures. Include all tests in `process_adapters::model::catalog_cache::tests`, `app_server::session_model::tests` and `app_server::session_selection::tests`; patched also checks every possible byte against the previous display format and the SHA-256 known answer for `abc`. These cover disk catalog read/write, saved selection, cold resume, changed provider and scope. **33/33 before (2+17+14), 34/34 after (2+17+14+1)**. No live provider or GUI.

**Comparative witness.** Unit mode intentionally disables production `snapshot_path`; for that reason the separate `verify-digest.py` compiles the exact stock and patched non-test path function, model binding hash/format expression and selection hash helper with the same pinned ring library. In a private temp directory, compare 256 binary input strings and 256 keys (all byte values) in each of 3 process environments: absolute Unicode XDG cache path, relative XDG path falling back to HOME, and absent XDG also falling back to HOME. Both versions build the exact expected filename; a temporary marker written using one version is read through the other's path, both directions. Markers test filename interoperability, not catalog content validation (the real native suite separately checks that). 768 A/B cases per run, repeated twice.

On this x86_64 Linux machine the allocator counts for one 32-byte digest, outside input serialization:

| Action | Allocation/reallocation calls before → after | Cumulative requested bytes before → after |
|---|---:|---:|
| Scoped model binding (hash and encode) | 35 → 1 | 368 → 64 |
| Entire catalog snapshot path, absolute temp XDG | 43 → 9 | 1076 → 772 |
| Relative XDG with HOME fallback | 46 → 12 | 1107 → 803 |
| XDG absent with HOME fallback | 45 → 11 | 1099 → 795 |

Path byte counts include the temp-directory name and may vary by environment; each comparison used the same directory and both outputs were identical. The existing profile preference already used the economical encoder; no saving is claimed for it. Counts are not total process PSS, cold startup or network speed.

Reproduce the witness with `python3 verify-digest.py <Core-git-clone> ready.patch <cargo--message-format=json-artifacts> <rustc>`.

`ready.patch` SHA-256: `7979da8092138d517a8690c2558d61318507221a9ea5a0203b39b2d63f3dc851`.
`verify-digest.py` SHA-256: `a86c21c7959805f0b5e8d8df3a997ef758a5c95b10dee41ff52cdbfb61e00a2a`.
