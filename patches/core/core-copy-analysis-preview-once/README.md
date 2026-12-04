# B83 Core: copy the turn preview's existing UTF-8 once

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. The read-only /analysis turn overview decoded and re-encoded every preview scalar into a growing String. Take the first 180 scalars by byte boundary and copy once; a text already at most 180 bytes needs no boundary scan. Keep the original UTF-8 (including whitespace, NUL, combining marks, and a partial grapheme at the scalar limit), without trimming/ellipsis. Selected detail retains the full task text. Query/freshness/validation, wire fields, order and errors unchanged.

`./run.sh` compiles exact old/new project/turn_details source and the candidate preview helper against warm Contracts, anyhow, serde_json and uuid. Two native tests pass: 6,534 direct prefix checks across ASCII, 2/3/4-byte scalars, whitespace and controls, combining sequences, 180-boundary, short, and long input; 82 full serialized projection/error pairs over empty, default, each named turn and missing turn with mixed saved statuses. This constructs inert records before projection; not a live HTTP test or whole Core/Portable build.

On 4,096 synthetic turns with 270 mixed-width scalar prompts, measured projection allocation requests 12,311→4,119, total requested bytes 5,279,516→2,662,172, stage peak additional bytes 2,940,944→2,129,936, 21 interleaved medians 5.127→2.425 ms. Long ASCII 2.747→1.841 ms, short mixed 2.518→1.361 ms, 6-byte ASCII 1.324→1.314 ms with overlapping quartiles. Measurements exclude fixture construction and output serialization. Allocation deltas start with supplied journal already allocated; not RSS, disk read time or end-to-end latency.

`./coapply.sh` verifies strict standalone, #1441+B64 in both orders against B83 (identical tree), and clean application to b83start. No publishing.

Применение: git am 0001-core-copy-analysis-preview-once.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: bbaef0d99ec74a38b306a9ecc68dd25a5c6197b6
Дерево: 1442ce140f4c49cff34686f736bbb74db47c1c35
