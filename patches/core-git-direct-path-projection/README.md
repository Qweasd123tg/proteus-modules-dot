# Core: project Git path decorations directly from porcelain

Base: `Proteus-harness/Proteus-core@9086414315e74c24fa576024025bf16255ade7a1`.

**Remove:** the Files extension's compact `GET /workspace/changes/paths` used to allocate the full status representation, including rename-source copies and serialized index-stage text, and then map that representation into path/status-only rows. One parser now validates each porcelain record and supplies borrowed fields to the selected projection. The compact path constructs only its response rows; the full view still constructs its original data and the badge only counts.

**Keep:** the existing Git launcher, command flags, session/workspace routing, read-only checks, path-prefix handling, rename record validation, output bounds, record ordering, short HEAD resolution and status semantics. The full changes endpoint still owns diff statistics and revisions, and retains the exact normal and conflict index-stage representation.

**Verify:** strict forward/reverse apply. Native Git tests cover non-repository fallback, scoped rename/untracked paths and an actual merge conflict. The compact response still matches the projection of the full response. No whole-app timing or memory estimate.
