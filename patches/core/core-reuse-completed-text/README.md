# B95: reuse the streamed String on final live text replacement

**Ready**, only existing assistant-answer and reasoning rows in the live display projector. Base Core 5c110430ce62b1e57dc700294289ca44b0a2aef9, exact Core queue index /tmp/b94-upstream/fresh-queue-index._ve183j4/core.index.

Completion text is authoritative: it can be longer, shorter, or different in the middle, and must fully replace the previously streamed text. Previously the projector allocated an entirely new String and retained the old one until assignment, even when the old buffer was exactly the size we needed. Both final replacements now share one capacity-aware helper: clone into adequate capacity and trim slack; if the final text cannot fit, use the previous exact fresh allocation. No extra text equality scan, no retained large capacity after shrink, no text content, role, phase, row order, date, streaming status, offset/overlap logic, thread/scope, transport or wire changes. Opens a new row and receives deltas as before.

- ./run.sh: exact fresh turn_progress/text.rs and existing overlap helper, real Contracts transcript/phase/id types in a focused native Rust bridge; **3 tests**, **7,200 byte-identical per-update JSON snapshots**, explicit coverage for late completions, UTF-8 split/gap/conflicts/overlap, blank output, deleted whitespace reasoning, changed phases and shared answer/reasoning IDs, with descending timestamps. The surrounding live EventSink/HTTP/whole Core build was not run; caller code untouched.
- Exact-sized existing 512 KiB buffer: both unchanged and revised complete text, assistant and reasoning, **1→0 allocator requests; 524,288→0 gross bytes and additional logical peak**. Candidate pointers remain the same; bytes copied into existing allocation once.
- Existing 1 MiB buffer, completed down to 512 KiB or 4 KiB: shrink request still present under measured allocator interface, while additional logical peak 524,288→0 B or 4,096→0 B. The returned capacity matches final length on this toolchain. No claim about a realloc implementation's transient physical memory. Growth fallback 524,288→768,000 B preserves 1 request and 768,000 B additional logical peak before and after.
- 18 interleaved pairs per shape and role. Exact-size 512 KiB median formatter slice about 17→13.5 μs, timed ranges overlap, so no general latency claim. Metric is this replacement stage only (already-held display text and incoming event excluded).
- Rustfmt clean, exact standalone and strict queue combined both orders produce the same tree; no current queued patch owns text.rs. ./coapply.sh uses private /tmp index and objects only. No shared source changes or publication.

Применение: git am 0001-core-reuse-completed-text.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 25c9d260ac929a9d019df2d0256ffc132148d1c9
Дерево: 40053d72c43ef0a9a4f353f156b8a9662a1d7c4c
Компонент комплекта: core
