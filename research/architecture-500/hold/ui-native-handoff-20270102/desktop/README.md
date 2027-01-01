# Desktop: two independent architecture candidates

**Draft / source review GO / native and performance HOLD.** Base: `Proteus-harness/Proteus-desktop` `413174aefabab1876ab9712aee37a784cf59a40e` (main HEAD rechecked). Safe Rust UI changes only. No accepted patch number, build, benchmark result, app-branch changes, pins or Forge changes. Both candidates independently apply to the exact base and affect disjoint file sets. No ordering prerequisite; composition still requires a native test run.

| Candidate | Files | Arithmetic target only |
|---|---|---|
| Sidebar V2.1 | `src/conversations.rs`, `src/ui/motion/{disclosure,mod}.rs`, `src/ui/panels/{session_list,session_row,sessions}.rs`, `src/ui/prefs.rs` | 50k catalog rows × 120 eligible stable renders: inclusion visits 6M → 50k (−99.17%) |
| Saved-child document tabs V1 | `src/ui/tabs/{catalog,tab}.rs` | 8 saved documents near end of 50k rows: ~400k → ~100k catalogue visits per qualifying frame (−75%) |

These are explicit operation-count hypotheses, not measured CPU time, RAM savings or FPS, and they do not imply application-wide gains. Rebuild and ordinary controls may reject either design.

## 1. Settled sidebar V2.1

Avoid rebuilding the entire structural sidebar arrangement for unchanged admitted default layouts. Keep at most one small (≤256 entries) structural projection for a large (≥2048 rows) catalog. Invalidate with separate mutation identity tokens rather than retaining the actual catalogue/preferences owners; labels/status/notices and active visible presentation still resolve on each frame. Search, folds, rename, archive/branch expansion, incomplete Codex snapshots and running window disclosures take the original path. Existing shared `RowReveal` retained; no vendor edit. Original listing builder and anchor block preserved (three mechanical borrow/limit substitutions in extracted helper). See `sidebar-v2.1/DETAILS.md` and exact manifest.

## 2. Saved-child document tabs V1

Use the existing per-draw `CatalogLabels` owner for a separate lazy index of requested saved child labels, keyed by exact session UUID plus directory. Preserve first matching row, live parent fallback when no row, visible ordering, busy status and custom labels. Ordinary chat lookup and indexing stay unchanged; short or small strips use direct lookup. Large mixed strips can perform separate catalogue scans and incur temporary key admission cost. No persistent data owner. See `saved-child-tabs-v1/DETAILS.md` and exact manifest.

## Static validation and remaining native gate

Exact before-blob identities, strict zero-fuzz forward/reverse source equivalence and candidate patch hashes are recorded independently. Added real-type source tests have not been compiled. Recheck the live base and lock graph before building either candidate. Required native tests: catalogue/prefs/folds/anchor/child labels; real mounted tab strip with identity collisions, missing rows/live parent fallback, custom labels, closing/dragged previews; sidebar motion/reversal, external preference changes, detached window divergence, all fallback cases. A/B compare real synthetic 20–50k catalogues, small/large/mixed/fresh/steady and invalidated cases, with A/A calibration. Capture CPU, actual allocations, memory retention and copy-on-write behavior, exact visible UI outputs and scroll/anchor parity. Real device GPU measurements are necessary for FPS claims. Reject material ordinary regressions or no meaningful gain. No merge or accepted count until native and measurement gates pass.

The verbatim DETAILS files preserve candidate-authoring checkpoint status; this handoff records subsequent source-peer GO, without lifting the native/phase HOLD.
