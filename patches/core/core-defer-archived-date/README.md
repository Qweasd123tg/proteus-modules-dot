# B87 Core: don't resolve dates for invisible archived rows

Exact Core 5f47abc619b0086c0a09ab52d82eb2e65f59977a. Borrowed archive rendering previously looked up a message and every part date before the existing visibility/de-duplication iterator decided whether any part would display. Do the same date projection only after one part survives that iterator. A known staged date is still used. Never change the earliest-event rule, non-display identity tracking, timestamp or message order, annotations, revision checks or any storage/permission paths. The loop still sees each part and performs the original eligibility/dedup mutation.

`./run.sh` compiles the exact before/after renderer and Contracts against warmed artifacts. 39 native tests, including 360 strict archive result/error/scan-order pairs covering repeated parts during validated compaction, reset, signed/backward clocks, and staged parity separately. Prior hosted-call dates, citations/duplicate tools and delayed reasoning tests also run on both sides. The first experimental fixture was correctly rejected by strict validation (a Trace-scoped part was invalid in canonical conversation); only validator-accepted archive cases are used for the reported proof.

19 interleaved pairs with 4,096 messages × five parts and five compacted replacements: full renderer over supplied already-validated records median 53.333→48.443 ms (quartiles 52.593–58.481→46.636–50.120 ms), and isolated 20 duplicate render passes 34.813→14.951 ms. Single-part replacements (4,096 ×1) and smaller no-compaction control (1,024 ×1) overlap for full renderer. No actual HTTP, filesystem journal reads, full Core/Portable, or memory metric.

`./coapply.sh`: exact standalone, #1476+B66 both orders and b87start queue 60409f9d→3d5e9666. All evidence and source bridge disposable under /tmp, no publish.

Применение: git am 0001-core-defer-archived-date.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: f340a2f222c9c9b1a453bdb5f43747ee71cc44ff
Дерево: d88c02a606d437e631d9e474bd949a50d29ee3e9
Компонент комплекта: core
