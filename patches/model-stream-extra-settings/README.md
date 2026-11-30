# Extensions: Model consumes settings directly from host state

Base: `Proteus-harness/Proteus-desktop-extensions@0377b7155cca744f9fbf8d0a32c4eae175359140`.

**Remove.** Previously the SDK collected all valid select rows into a vector, then Model filtered them into a second vector, even if its badge needed only to know whether a single extra row existed. Now the SDK exposes a borrowed iterator over its existing select policy. The Model popup peeks and then renders from that same iterator. The badge stops at the first extra row.

**Keep.** The SDK remains the owner of select admission, original order and the first matching control. Model remains the owner of hiding its three dedicated controls from the extras list. The existing vector-returning SDK method remains as a compatibility API over the same iterator. No changes to wire contracts, action routing, setting scope, permissions, or pending values.

**Verify.** Strict forward and reverse application on the pinned base. Borrowed source-row identity, invalid/reserved rows, external setting approach and output order are covered by locked tests. Independently rebuilt Model processes produce identical normalized frames using the repository's native synthetic harness. The patch also applies unchanged after Dot #1092 and #1108. No whole-app timing or memory claim.
