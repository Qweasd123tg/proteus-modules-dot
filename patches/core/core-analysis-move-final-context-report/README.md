# B64: move the final accepted context output in historical analysis

Exact Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`; one production owner `crates/proteus-core/src/app_server/http/analysis.rs`. The #1441 inventory-read optimization is separate and strictly co-applies in both orders. The same patch strictly applies to a copy of `b64start-core.index`; results in `coapply.log`, no changes to the real queue.

The read-only historical context view projects the compact diagnostics contribution to the already published full output response. Before, it cloned the materialized message payload even for the final accepted diagnostic, then immediately discarded the scratch context containing the original. Move that final output. Earlier accepted diagnostic reports still get their own snapshot, because a later accepted contribution may use or change the scratch. Failed steps are not accepted contributions. Locate the last accepted step with the same double-ended filtered iterator; all accepted responses still call the same owned hook validator once in exactly the original order whenever the old context-diagnostic gate enables projection. Invalid turns, invalid accepted contributions, non-context and no-diagnostic traces retain their original behavior. There is no change to executing hooks, Workflow Replay, permissions, storage reads, the wire or journal schema.

The 11.72 MB private native test used exact old/new project and detail functions, the real Contracts hook validator and warm session-semantics validator. Both tests passed, including **66 byte/error comparisons**: cold valid fixtures validated through the native journal projection, only/earlier/final diagnostic, final accepted Continue, context replacement, trailing failed contributions, no diagnostics, other event type, missing requested turn and malformed typed candidates at different accepted positions. The original trace input and durable output remained identical. No source-writing action or live RPC was used.

With a synthetic 1 MiB prepared context message:

| Accepted contributions | Extra requested Rust bytes before → after | Extra heap high-water before → after |
|---|---:|---:|
| Diagnostic last (possibly followed by failed step) | 3,152,614 → 2,103,053 | 3,148,518 → 2,099,357 |
| Diagnostic followed by accepted Continue | 3,152,614 → 3,152,614 | 3,148,518 → 3,148,518 |
| Prior diagnostic/replacement, then final diagnostic | 5,253,228 → 4,203,667 | 4,197,537 → 4,197,533 |

The multiply affected path already peaked while materializing an earlier output; no meaningful peak gain in that case. This is the isolated projection stage, not end-to-end latency, PSS/RSS or a full Core/live HTTP/storage/Portable run. No publication.

Применение: git am 0001-core-analysis-move-final-context-report.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 59b6161735f00acc34c9fa8e22112b74adcaef73
Дерево: 301d004c007e585bd9ae31bf1f160c5e5a223c51
