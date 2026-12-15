# Desktop: one lookup for a pending user-input request

**ARCH184 / proposed #0887**. One private `Session::pending_user_input` replaces three independent searches of the **same** current server snapshot in the open chat: card rendering, option toggles, and submission eligibility. The search borrows the first exactly matching identifier from the same ordered list. It neither clones the request nor normalizes, caches, or rewrites the snapshot. **4 product files, +13/−21 lines; −8 lines and −82 UTF-8 bytes.**

These are not three interchangeable routes. Rendering still shows the existing “Отправляю ответ…” state while a matching request is in flight. The click/digit path still requires a selected question, rejects an in-flight edit, checks a retained row's request/question/label, and preserves single- and multi-select behavior. The network-bound handler still checks Core support, read-only and in-flight state. Missing-snapshot rows still return false (before handing off to the shared lookup they may now read the side-effect-free selected ID and membership guard); no state, calls, or notices are added. Skip, dismiss, normal send, free text, paging, focus, destination session, payload, success/error settlement and connection fencing are unchanged. Mobile resolves its own fresh snapshot and is not redirected through the Desktop chat state. Approval IDs, new-card detection, draft pruning, stream authority, picker labels, and public contracts are untouched.

## Exact artifact and restore

- Desktop current `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → 7744dbfe19f943fda871060148b314486bef31e0`.
- Archived clean `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → 9e04ab85603eba8cca390e18f5ba5fb20d29debd`.
- Dot `53b629e835102229ced15474ac8084cabbd536a6` through #0885: all 99 applicable Desktop entries checked with exact before/after trees and reversed. `f3ccb503a1662461a8bd31fa8af3475913741f03 → 809e898873b8ef69dcf906655a7af4633f890557`.
- One patch covers all three. Strict forward/reverse and exact rollback on all; optional R18 (`src/ui/chats.rs`) commutes (`9fa685be73665dc18749d0f19501571171744bb7` both), outside this patch.
- Patch SHA-256: `0c23b174d7dbe03d8fda674a50099ef5f62661d8c29bb3440fb5a63290d691b6`.

## Headless source differential

**4 passed per tree × 6 trees** (before/after clean, archived stacked and current). **4,320 deterministic observations per tree**, identical SHA-256 `969b21cd07a953f2b0c857810ee34b6ee784a01d2725f2a442e48bce77ac60f9`. Cases include absent/empty snapshots, duplicate and unrelated IDs, empty and paged cards, live vs read-only vs no Core, render/send/edit during in-flight, retained row invalidated by page/id/label, Unicode and free text, skip/dismiss, success/error settlement and a separate stale-connection callback check. Eight one-rule mutations compile and are detected by explicit assertions or the matrix hash.

Rust fixture extracts the actual changed functions, queueing/ACK closure, routing/selection guards and relevant draft methods. The purpose-built tests use real pending/request/response DTOs. Warm contracts compiled from `ef797c48ce4b10e39b821d90f50b45593b26ff4d`; declarations in `contracts/user_input.rs` and `app_protocol/{pending,approval}.rs` match pinned `438d692256c7ba7816752ce707d71127a6ceed73` byte for byte. Frame/notice/focus rendering and asynchronous transport are typed doubles; tests inject accepted snapshots rather than exercising SSE. No full GPUI window, real socket, model, cold-start or app RAM claim. Existing Desktop GPUI/HTTP tests are unchanged and were not run.

To rerun, pass the actual Desktop source checkout(s) to `bash run.sh SOURCE [SOURCE2 ...]` and matching compiled dependency bundles via `PROTEUS_RUST_ENV` and `PROTEUS_TEST_RLIB_ROOT` (the latter contains Cargo-style `*/*/out` directories). `bash mutate.sh PATCHED_SOURCE` runs negative variants in disposable fixture files only. No remote changes.
