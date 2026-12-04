# B86 Core: transfer a detached run's output into the existing terminal event

At Core 5f47abc619b0086c0a09ab52d82eb2e65f59977a, a successful run already had an owned AgentOutput. Session publication deep-cloned it for TurnOutput even when the result receiver was permanently gone (the asynchronous HTTP send usually drops it). Observe Tokio Sender::is_closed under the existing run lock. With no reply consumer, move the original into TurnOutput. A connected reply still receives the original and the existing event still owns a copy. If a receiver closes after the check, keep the safe ordinary clone; a closed oneshot cannot reopen.

ReservedRunCompletion moves only its result into the publication callback; the finalization/display guard lives until after it returns, exactly as before. ExecutionUpdated, snapshot, registry release, settled watch and reply order remain unchanged. Success/failure/cancellation/timeout classification, typed errors to connected consumers, event JSON and failed snapshot precedence are unchanged. Transport API/wire, permissions, admission, session content and storage are untouched.

`./proof.sh` compiles exact app-server publication, ReservedRunCompletion, status classification and run settlement-tail extracts with warm Contracts/Tokio. Uses an inert event/registry/guard bridge and real Tokio oneshot/watch, not a live HTTP request. 2 native tests, 80 byte/error/status/order pairs: open and already-dropped reply, ordinary/process-peer display, success/typed timeout/cancel/wrapped/outer errors, snapshot failure. The test checks guard held during terminal publication, released before execution/snapshot, settled signal and the original text pointer moved into the event for a dropped reply.

For one synthetic ~769 KiB text+nested JSON output with already-dropped reply, 20→7 allocation requests and 788,645→1,094 bytes total requested. Stage additional peak 788,581→1,030 bytes; input prepared before the meter and event held. A connected reply keeps 20 requests and 788,645 bytes exactly. No process RSS/end-to-end timing, no full Core/Portable run.

Strict standalone, independent both orders with #1458/B32/B36, and b86start ef5148f1→60409f9d. No publish.

Применение: git am 0001-core-move-detached-turn-output.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: ad3a1000c7e274336fe309c58eac2e4434501091
Дерево: df8724e178862724ebcfe3887b2c34852a798e4f
