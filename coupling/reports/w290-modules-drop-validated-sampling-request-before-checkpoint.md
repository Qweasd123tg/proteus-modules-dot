# W290: Codex releases the completed sampling request before its final checkpoint

Proteus-harness/Proteus-modules at f01caab3a939fe7ba415e4a6e95f6d6478331cdb, checked against Dot c78a400. One explicit drop in private coding-workflow/src/codex_loop.rs. A CanonicalModelRequest owns an independent prompt history, tool schemas and controls. After complete_sampling_request (including reconnects, usage accounting and in-flight tool drainage), event emission and the last existing validate_codex_model_response, the request is never read again. Its lexical lifetime used to overlap another durable checkpoint. It now ends immediately upon completion of validation. No request/response fields, retries, usage, cancellation, validation, permissions, event or checkpoint ordering are changed. The earlier checkpoint while consuming stream output continues to retain the request by design.

Actual native workflow with inert in-process fake host, real model request construction and authoritative history ACK, read-only tool spec selected but nothing executed; no network, accounts or external tools. Synthetic 32 or 5,000 previous assistant messages with 256-byte filler, first invocation, three replicates for normal success, follow-up (two requests) and final checkpoint error. The host keeps diagnostic copies of requests/checkpoints, so it does not estimate production PSS. Assertions covered the current user anchor, prior request history, retained limits and tool visibility, output message identity (not duplicated), second response on follow-up, and history on error. All 140 coding-workflow native tests passed in each of stock, changed and stacked builds; this includes 139 original tests and 1 fixture. Stack #1421+#1428+W287+W288+W289+W290. Direct and reverse strict apply verified. 54 independent fixture processes over all three trees, using cached dependencies.

| Full successful test invocation: bytes above entry | Before | W290 alone |
|---|---:|---:|
| 5,000 rows, streaming checkpoint | 11,792,505 | 11,792,505 |
| 5,000 rows, post-validation checkpoint | 11,385,414 | 8,598,609 |
| 5,000 rows, maximum in entire invocation | 15,357,813 | 15,357,813 |
| 32 rows, post-validation checkpoint | 89,430 | 68,765 |

The released 2,786,805 B (2.66 MiB) at the 5,000-row boundary is a reduction in overlapping live Rust heap, **not** a reduction in the measured whole-call peak (and not a Desktop, idle or process-tree memory measurement). On a follow-up, first/second post-validation checkpoints lost 2,786,805 and 2,787,106 B. Neither the first streaming checkpoint nor the full peak moved on W290 alone. In particular this is not a fix for history-open PSS when no model turn occurs.

ready.patch SHA-256: 0e0f856ac78527441a78db7d197f546b4568134193bd70fc651d027c244ed0a1. Receipts: 11ad5f6b96028be482610fefbef46c50ac38781985527a03501c7068d4b4aaee.
