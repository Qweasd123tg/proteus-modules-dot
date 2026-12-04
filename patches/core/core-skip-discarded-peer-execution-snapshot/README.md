# B108 Core: do not build a discarded process-peer execution snapshot

READY. Core 5c110430ce62b1e57dc700294289ca44b0a2aef9, exact B107-result/B108-start
queue 0e33da3efad564db82cdc09735b8618973e94c66 →
7469d52df828a78e1d018213cf80ddcbcea00018. Strict standalone and both orders.

RunRegistry::publish clones active and last AppRun to make ExecutionUpdated.
The existing AppEventPublisher::send already drops that UI-only event for
process peers before touching view, sequence, pending, or binding state.
Guard the payload construction by the same immutable output-mode predicate,
after the same worker-idle watch update. Session mode still calls the original
send path, including idle-side follow-up. Detached process peers keep the same
immutable output kind. All admission, cancellation, errors, transport,
authorization, and lifecycle behaviour remain as before.

./run.sh: **2/2** focused native tests, with exact registry publish, idle watch,
snapshot and event admission methods, actual Tokio watch/broadcast and public
execution/event DTO, inert downstream emitter/sequence/binding counters.
**432** peer/session/no-receiver fixtures compare event bytes and emission
sequence, watch value and notification/version, and binding-drain call count.
Not a full server, process-peer stdio or integration runtime test. Source DTOs
for warm dependency match current pin.

At one synthetic publication with a 32 KiB active intent and a 256 KiB last
error, peer mode performs **4 → 0** Rust allocation requests, **294,923 → 0 B**
gross payload copy. Session mode remains **294,923 B**. This is a discarded
payload demo, not an estimate of ordinary error sizes or application latency/RSS.
No publication.

Применение: git am 0001-core-skip-discarded-peer-execution-snapshot.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 16eaa87f91f957b68b9048acdc4323870f710eec
Дерево: e23aa64bbf5afcbc7a9c58e6c267dfc7a1e0be52
Компонент комплекта: core
