# B76 Core: release the full cache header before decoding the saved tail

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. A validated saved or newly published HEAD held unused conversation/context page indexes, full accounting history and tool inventory while retrieving and decoding the bounded transcript tail. Move out only the validated transcript section plus the response's source, summary, revision and base. The original Typed Header validation still reads and checks everything; the exact same checked range reader verifies selected page hashes, typed rows and bounds. The digest is computed after the same page read and post-read source recheck remains, as do warm startup selected rows and cursor values. No named-page path, usage clone, file/cache format, revision, access, or error behavior change.

`./run.sh` compiles both exact read_saved_view/load_saved_view/load_published_view, actual cache header/validation and page/pack reader with matching warmed Contracts, plus an in-memory inert storage boundary. 7 tests, including 96 paired wire/miss/ordered-read checks for empty, single, exact 50, cross-leaf and multi-leaf tails. Cases include a moved source after decode, bad usage identity, section shape/count, missing leaf, hash corruption and a hash-correct malformed typed leaf. Exact allocation count/bytes except lifetime in each paired route; no live storage/HTTP/GUI/Portable or full Core tests.

Synthetic history with 50,000 canonical rows/4,000 usage rows/1,000 tool descriptors retains about 1.13 MB fewer Rust bytes at the first page read. Peak of the full local bridge was unchanged for short text and ~4.9 MB tails (header deserialization dominates), but reduced 17,566,790→16,432,155 B for a ~16.4 MB multi-leaf transcript tail and 131,125→126,995 B in the small header/tail fixture. Final retained bytes and cumulative allocator requests are identical. No whole-app PSS or speed claim.

`./coapply.sh`: strict standalone, B37+B38+B58+B75 in both orders and complete b76start projected queue; no published changes from this lane.

Применение: git am 0001-release-saved-view-header.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 9f841765223a4f7a0e472a881cf880fe6e7eef30
Дерево: 85683f19229f98c8b78bd9937cc3f0cfd55b251a
