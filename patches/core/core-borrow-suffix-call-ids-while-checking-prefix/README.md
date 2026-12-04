# Probe transcript append call identities by reference

Core 5f47abc619b0086c0a09ab52d82eb2e65f59977a; one owner, `crates/proteus-core/src/core/session_store/remote/view/prefix.rs`. `candidate.patch` applies independently to that revision. No existing queue packet touched the owner in the preflight.

When certifying a suffix for an incremental transcript, the index only asks if a call ID is already known. The previous writer first copied its whole string, probed the prefix HashSet, then freed it, both for hits and misses. The seven call sites now use one private borrowed lookup. Building a prefix still inserts an owned exact string by the same method as before; there is no new hash, key normalization, or cache/API change. UUID-keyed lookups, all other identities, repeated suffix IDs, hidden parts and the citation fallback remain unchanged.

## Evidence

`run.sh` compiles the exact old and new owner source along with the unmodified packed certificate and JSON size implementations at the pinned SHA and existing Contracts dependencies. The inert fixture constructs typed records only; it never invokes tools. For each of eight ways a call ID is recorded, a singleton certificate encoded identically, and each implementation read the other's file contents. The cross-entry matrix checked 384 paired results, including matching and distinct Unicode, unknown empty ID and repeated suffix probes, plus trace-scoped parts and rejecting a citation-bearing suffix. Bounds and storage protocol are unchanged.

In 4,096 suffix probes over eight shapes with 47-byte fixture IDs (half previously present), the isolated stage went from **4,096 temporary allocation requests / 192,512 bytes cumulatively to zero**. Its measured extra allocation peak went from only **47 bytes to zero**, not 188 KiB of process RAM. No timing, full-suite, storage-worker, Desktop or Portable claim. Native binary deleted after run; exact probe and log retained.

Применение: git am 0001-core-borrow-suffix-call-ids-while-checking-prefix.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 937be716c74ddb29c5a7ea1000d0337f73315784
Дерево: b9a1e6b8f399b654fe73893e2a0b1bc18668bc0c
