# B96: reuse owned plain text when projecting a no-store transcript

**Ready**, Core base 5c110430ce62b1e57dc700294289ca44b0a2aef9; current queue /tmp/b94-upstream/fresh-queue-index.au8g2bob/core.index.

The no-store completed transcript fetches a private owned runtime history, then used to pass it by reference and allocate another String for each displayed text. The new owned renderer moves a sole Text part only when it already has exact capacity (usual owned history copy), through the current display row constructor. A blank sole Text still renders no row. Every other input uses the unchanged mixed renderer, then the owned input row drops as it is consumed. No role/scope/phase/date/order, payload handling, and no tool behavior, access, archive, validation, or storage protocol changes. Runtime history and display rows remain separate; the private already-owned history copy is the one consumed.

- 3 native tests, 240 strict byte-identical full output pairs including roles, scopes, phase, empty/whitespace, multi-part text, Unicode/opaque parts, late reasoning with shared message ID, images, and recorded inert tool display metadata. Separate pointer/capacity proof: exact-capacity text allocation moves directly, spare-capacity case sees the same old clone and drops spare. Exact fresh transcript code/row helper/role match extracted from staged source with warm actual Contracts. Surrounding runtime/AppServer call path verified by source and strict apply only, not a full test/build or native app run.
- 14 interleaved pairs, 4,096 messages × 1,141-byte parts:

| Input shape | Allocator requests | Gross allocation bytes | Additional logical peak bytes | Median render (ms) |
|--|--:|--:|--:|--:|
| One exact-size Text part | 8,214→4,118 | 10,145,356→5,471,820 | 7,424,016→2,276,372 | 1.77→0.83 |
| Two Text parts, unchanged rendering fallback | 12,310→12,310 | 15,085,132→15,085,132 | 12,101,712→1,871,167 | 1.71→1.80 |

Peaks are signed allocator deltas during projection, excluding the already-owned input. Fallback releases rendered input rows earlier rather than reducing total allocation. Timing ranges overlap both shapes; no application-wide latency/RSS claim.

- Rustfmt passes. Strict standalone applies and both current queue orders give identical exact tree c592d519ee85→8244a2022253; no prior owner on either touched file. ./coapply.sh uses private /tmp index and objects. No shared edits or publication.

Применение: git am 0001-core-own-no-store-transcript.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: f163ba14599ea3478dfc63b0da1af84f1a5c3163
Дерево: 6c4690924c37e41b16d53289a72fca9fc4dd817b
Компонент комплекта: core
