# B79 Core: borrow the pending usage ledger for the compact latest response

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. The /usage/latest route previously asked /usage for an owned usage report and then used at most one record. During in-progress startup publication this deep-cloned the whole otherwise immutable report. Share the original addressing and blocking read path: after the same pending freshness check the compact selector borrows while its Arc is held only inside the synchronous projection; a saved header or worker reply remains owned. Full reports still use owned values (and still clone pending data when needed). A remote snapshot guard is released before projecting the complete worker response. No new storage/HTTP protocol, gating, resolution, provider/model/filter/tie/error shape or freshness change; no claim about saved or cold usage materialization.

./run.sh: exact before/after HTTP route and query functions, ownership methods, actual async blocking dispatch and warmed Contracts/Tokio on inert session/storage boundaries. 3 tests, 840 paired route bytes/errors/ordered call traces for both large/compact responses; fresh vs stale pending, saved and worker reads, wrong replies, scope and path failures, and invalid/partial/duplicate query combinations. Separate last-row tie/unknown usage and provider filter checks. No real HTTP request/worker or full Core/Portable.

For 4,096 pending rows, addressed latest selection allocated 9,038→25 times; gross 833,469→2,107 B and local allocation peak 833,105→1,743 B. Identical retained response bytes. The measured removal is one report clone (831,362 B) on that specific stage, not process PSS/RSS or an all-route RAM claim.

./coapply.sh: strict exact standalone, #1458+B58+#1441/B79 both orders and b79start projected queue. This lane did not publish.

Применение: git am 0001-borrow-publishing-usage.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 672314054064711c09ff04b20f2add98f0124fc5
Дерево: c8720ebccbde49cebd47d91eddb715ae0cf37dd1
