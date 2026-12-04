# Core approval preview: format only the displayed prefix of a file write

Owner: Proteus-harness/Proteus-core `339d1582ac9b197b5c83e000545daf628b0e1bef`. Apply from Core with `git apply --check candidate.patch && git apply candidate.patch`.

The file-write approval displayed at most 20,000 bytes of the proposed text or positional line diff, but it first cloned/formatted the entire content and indexed every line. Keep the existing preview's exact byte range and warning, but build only the UTF-8-safe prefix; stop traversing additional lines once the next scalar cannot fit. A single oversized line may still need to be scanned by the line iterator in the diff branch, without making a full copy. The patch does not touch what the tool executes, path trust, canonicalization, approvals, file readers, scope restrictions, metadata the user sees, or write order. It does not replace the positional line comparison with another diff.

**Equivalence.** Native A/B of exact approval-preview functions, real Contracts DTO, real file reader on inert temporary fixtures, and injected outcomes for rare existing-file read classifications. Seven tests passed: 166 byte-identical whole DTO pairs and 1,139 matched body/diff pairs. Covered exact-cap versus over-cap marker, 1–4 byte UTF-8 boundaries, CRLF and combining marks, oversized first line, later edits, existing regular file, unchanged content, missing file, nonregular file/FIFO, binary/oversized files, relative and absolute paths, normalized-path and invalid input cases, and all six skipped reasons including uncommon read failures. The patch and shell preview builders retain identical rendered DTOs in cap checks. Existing two production regression tests pass for both old and new code; no tool calls were executed.

| Fixture (proposed input exists before monitoring) | Peak additional Rust bytes | Preview median time |
|---|---:|---:|
| Existing text, 20-byte input | 1,225 → 1,178 | 7.5 → 7.5 µs |
| Existing text, 4,760,000 B multiline | 15,204,537 → 72,889 | 7,295.5 → 59.5 µs |
| Existing text, 4,600,000 B single line | 9,241,118 → 60,118 | 788.9 → 379.0 µs |
| New file, 4,760,000 B | 4,801,041 → 41,041 | 405.7 → 10.5 µs |
| Existing file above read cap, 4,760,000 B proposed | 4,801,108 → 60,060 | 424.9 → 13.5 µs |

Fourteen alternating A/B pairs after warmup per fixture. Multiline gross allocated memory 30,470,345 → 127,195 B; first-line gross 13,861,975 → 81,783 B. Includes the real local file lookup where needed, not parsing/transmitting the major tool argument, confirmation interaction, running the write, or whole-app memory. No GUI/Portable or full Core execution.

Patch SHA-256 `5a9eafb2729560b3392d9eae098341b287c9ecefb403d865aece554734ba2ed9`. Standalone tree `24624809c245097c16d2fe077e96a4053c036f4a`; strict exact B144 Core coapply both orders yields `bdcb495d8579777a4a230fdd90ef1d20a612765b`.

Применение: git am 0001-core-cap-file-write-preview-early.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: b0be9b2151755c549bd5dd7a4e79d85d12425c4b
Дерево: 24624809c245097c16d2fe077e96a4053c036f4a
Компонент комплекта: core
