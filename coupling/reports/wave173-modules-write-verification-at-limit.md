# W173 — a full shared-history writer map may refresh an existing slot

**Base:** Proteus-modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`, Core lock `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; Dot dedup `868f3411ff351392ada24a2ebd27ade2323315bc`. This fixes the JSONL **writer**'s VerifiedNodes cache. It is independent of the existing read-side NodeCache/LRU change (#0724, superseded on this base).

**Defect:** after all 4,096 slots were occupied, an atomically replaced shared-history node with identical contents continued to carry its old cached inode stamp. Every subsequent pack compared the entire file again. The cap is for distinct nodes, not the number of times an existing entry may be verified.

**Change:** a full map still rejects new keys. For an existing key, change the stored stamp only after the bounded byte-for-byte comparison succeeds and metadata still matches the stamp from before that comparison. A missing optional re-stat at capacity still leaves the previous result and does not install a stamp; when there is room, the existing metadata error is still propagated. Wire format, slot limit, file creation, synchronization, file bounds, and Unix-only stamp policy are unchanged.

**Focused native tests:** 4/4 on stock, 5/5 patched (includes one new permanent regression). Compiling just the new regression against the old source yielded 0/1 at the stamp assertion; patched passes. Exercised the real pack entry point, both underlying atomic writes, hash and bounded byte comparison, ordinary history-location selection and locked crate versions. In a private directory a 32-message fixture wrote two genuine nodes; the other cache slots were filled synthetically in memory, leaving two actual files. Replacing one 66,062-byte file with identical bytes, then repacking **24 times**, reduced full node comparisons **24 → 1**, bytes returned by read calls **1,585,488 → 66,062**. Serialized references, file inventory and reported expanded length remained equal, and the map never exceeded 4,096. A new, untracked node was still compared on each subsequent call at capacity.

A deterministic replacement during the comparison did not admit a mismatched stamp; the next content mismatch still returned the original error. File disappearance at the post-check preserved both the at-capacity and below-capacity outcomes. Synthetic in-process fixture, not OS disk traffic, whole-app timing, PSS, full storage worker, or Cargo workspace. Patch forward/reverse and rustfmt checks passed.

Patch SHA-256: 29d0eb38a5e454de9e2e303c29059669fae6ae9bfe2e9f63565ced7f0cf8da0a.
