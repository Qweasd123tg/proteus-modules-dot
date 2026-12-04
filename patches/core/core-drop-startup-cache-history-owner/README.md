# B97: release the owned canonical conversation before transcript cache writes

**Ready**, limited to the existing owned startup cache publication path. Base Core 5c110430ce62b1e57dc700294289ca44b0a2aef9, exact active Core index /tmp/b94-upstream/fresh-queue-index.6ib5r9nu/core.index.

After the conversation content is written, the remainder of this path uses only the already-computed context counts. Previously the match arm used a wildcard for history and moved only the summary; the outstanding history field stayed live through the rest of the function. Explicitly drop that owner immediately after the existing write succeeds. That releases the entire canonical history and spare scratch (plain/compact and full), not one leaf. It does not skip validation, alter the borrowed cache path, change serialized facts or source/revision guards, move any runtime state, cause or suppress a cache write, or change ordering/error handling. File format and HTTP are untouched.

- ./run.sh compiles exact before/after save_model_sections, its actual cache ownership and summary enum/match source, Header definition, and context size/summary code using real Contracts canonical, transcript and context types. Cache storage/write/prefix-encoder boundaries are deterministic inert traced fixtures; not a live storage/HTTP cache run. Full typed rows plus a compact String-owner fixture prove the destructor/retention behavior. **4 tests**, **200 success/failure pairs** with byte-identical operation trace and publish payloads across full/compact rows, owned/borrowed conversation, previous revision, absent/failure and partial-write outcomes (or same modified-independent result). Both unchanged size-counter tests pass.
- In 8 interleaved pairs around 8,192 × approximately 1,024 text bytes, net extra allocator bytes immediately before writing the transcript decreased by **11,509,760 B** (20,349,227→8,839,467) for full owned history, **8,691,919 B** (17,072,427→8,380,508) for compact owner, and stayed **20,349,227 B** for borrowed history. Measured conversation-write serialization dominates this fixture's total peak (only ~2.5 KiB peak difference) and gross allocation is unchanged. This verifies release time, not whole-process PSS/RSS or startup time.
- Rustfmt clean. Exact strict standalone and both orders against all current carry patches give the same Core queue tree 8244a2022253→415e4b7cd559. The fixture/binaries and patch proof used only private /tmp storage. No publish or shared source changes.

Применение: git am 0001-core-drop-startup-cache-history-owner.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 7e6858c61829863ed467e0c84c3b19b52142cc3a
Дерево: 9634ddd19a0cc17c3ed71a0a4e0d71e84eaa8f80
Компонент комплекта: core
