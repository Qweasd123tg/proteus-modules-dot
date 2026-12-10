# W154: scoped session catalog does not copy an unavailable workspace path

Target: Proteus-modules `da2899f32b4f15811c509d261d78d6f4717ea643`; the lock references Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Reviewed Dot `41dfbacf52f5a869c29ec6f343ec34e33c2f5a41`. The earlier r53 change streamed the *output spelling* (up to 256 B initial reserve); this change removes a separate *input path copy* on canonicalization failure. Independent of the preceding catalog source-stamp patch.

The workspace-scoped catalog tries canonicalization once; if the project's original directory has been removed or the volume is inaccessible, existing behavior is to encode the original path and use the same local catalog name. The old fallback allocated a second owned copy of the whole argument just to inspect its components. Keep the successful canonical PathBuf when present, borrow the caller's path otherwise. The choice of path, every component check/error, and every filesystem lookup remain in place. No changes to access, locks, storage format, or cancellation. The change does not optimize already-resolved workspaces.

**Verification.** Exact whole `workspace_dir.rs` and extracted unchanged production `visit_candidate_paths`, `catalog_entry` and `check_cancelled` compiled directly with Rust 1.95.0 (anyhow/tempfile pinned by Cargo.lock and checked against the prebuilt depfiles). Both variants passed 5/5 native tests, including 400 reference comparisons covering missing and existing paths, symlinks, loops, malformed components, escapes, NULs and non-UTF-8. The same two inert session directories were discoverable before/after removing a project; ordinary and audit callbacks and cancellation at each position gave identical outcomes, unrelated sessions stayed excluded. Also exercised an actual PermissionDenied on a temporary directory owned by UID 1000. No real user data. Rustfmt and clean apply/reverse passed.

Rust global allocator requests for 64 complete scoped discovery calls (synthetic catalog with no sessions under the requested name):

| Workspace | Alloc/realloc calls before → after | Cumulative requested bytes before → after | Additional peak live bytes before → after |
|---|---:|---:|---:|
| Accessible, path length 23 | 448 → 448 | 11,968 → 11,968 | 125 → 125 |
| Missing, path length 33 | 512 → 448 | 19,392 → 17,280 | 183 → 183 |
| Missing, stress argument length 131,109 with repeated separators | 576 → 512 | 16,813,568 → 8,422,592 | 131,419 → 131,164 |

A missing path saves one allocation of exactly the input byte length per call. The large row illustrates the bound, not a normal path or a reduction of that size in peak memory. These are isolated native checks, not a full Modules build, GUI, end-to-end startup, or PSS measurement.
