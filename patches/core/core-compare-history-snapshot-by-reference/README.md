# B104 Core: compare the borrowed cached-history source before refresh

READY for an ownership-only cleanup. Core 5c110430ce62b1e57dc700294289ca44b0a2aef9.
Strict standalone and both orders against the exact aggregate B104 projected
queue (including the scripts-only follow-up):
68acfb616693dfed5d45fd8941147ab68c1d7af7 →
646b5999ead9a82517a08daf17acc88beb85d977.

The unchanged-source cache check previously created a snapshot cursor with an
owned StorageSnapshot, then cloned that snapshot again for comparison.
Reuse its borrowed immutable descriptor with exactly the same session locator,
journal revision (both fields) and digest comparison. The transient backend
snapshot handle ID is still ignored when comparing sources. Existing Eq
uses that same predicate; comparator is nonpublic. OpenSnapshot, explicit
scope/error guards, projected vs strict fallback, RAII ReleaseSnapshot and
payloads remain unchanged. No authorization or storage request changes.

./run.sh verifies 3/3 exact focused native tests with real Storage snapshot
types and actual open/release/check logic, inert storage and projected/strict
fallback fixtures. **336** paired outcomes compare request bytes and order,
identities changed one at a time, same identity with a different handle,
failed/wrong/foreign open, projected vs strict fallback, error ordering and
Drop-driven release even on a missed or failed refresh. Not a full Core,
live worker transport, or Portable check.

1,024 synthetic cache guards (97-byte session key, 109-byte handle, 64-byte
digest) avoid **2,048 complete snapshot clones** (six string allocations per
guard in this fixture), or 552,960 gross copied string bytes in aggregate.
The storage Open/Release operations are unchanged; this is a small local
ownership fix, not a measured latency, RSS, or endpoint win. No publication.

Применение: git am 0001-core-compare-history-snapshot-by-reference.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 9443a33623265e2333398bf8ce1a1d5aba40538d
Дерево: a39cec3286fdc8c92c60a1e3f774cd63478e279a
Компонент комплекта: core
