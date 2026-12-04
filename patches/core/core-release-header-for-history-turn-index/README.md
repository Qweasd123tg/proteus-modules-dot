# B106 Core: release unrelated cache-header owners before reading prompt navigation

READY. Core 5c110430ce62b1e57dc700294289ca44b0a2aef9.
Strict standalone plus both orders against exact projected B106 queue
4f2ecc5d2374e49a0b3fa0a8c46c6e59a83a0a95 →
f8813ffe5212189bbbc5fd4505ff5ed1e3a00771.

The stored named /history/turns route checks the complete persisted header
before getting its optional prompt-position index or repairing it from typed
transcript pages. After that complete check, keep only the transcript section,
the source identity for any repair write, and the verified revision. Release
unrelated usage, conversation/context sections, summary and tool index before
reading the prompt-position index. Original exact checked-header rejection,
verified revision, typed page/pack and hash checks, offsets, user-row ordering,
bounds checks, source-bound correction and write-refusal behaviour all remain.
This changes no permissions, execution, append, full/paged history,
live-session catalog, or the B99 observer logic.

./run.sh: 16/16 native tests. Exact projected source before/after extraction
and real checked header/pages/packing/hash/DTO implementations, with inert
read/write backend. 72 A/B byte/request/write pairs for absent/valid/malformed/
stale revision/wrong count/out-of-bounds/duplicate/unsorted navigation indexes,
packed and unpacked records, plus checked irrelevant header failure, bad/missing
late body, corrupt pack, and refusal to write a correction. Full Core, live
HTTP, and Portable not run.

Fixture: 16,000 usage requests and 2,500 tool keys. Live incremental Rust
allocation at the index read falls **5,044,536 → 1,342 B** (hit or miss);
cold first transcript body stage **5,044,694 → 1,500 B**. No body is read if
the index hit is valid. Whole extracted path peak is **38,133,196 B** unchanged
because header decoding dominates, and gross allocations are identical within
each pair. This is shortened staged retention during I/O, not a whole-app
RSS/latency claim. No source host writes or publication.

Применение: git am 0001-core-release-header-for-history-turn-index.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 987a5fee1f988d714dd9959858c23e22d5e8f269
Дерево: c573952e3c18cd408767e4c210c7437d71b8a41d
Компонент комплекта: core
