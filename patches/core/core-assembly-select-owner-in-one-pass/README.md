# B107 Core: collect selected owners during assembly inventory construction

READY. Core 5c110430ce62b1e57dc700294289ca44b0a2aef9. Strict standalone and both
orders against the exact B106-result/B107-start queue:
f8813ffe5212189bbbc5fd4505ff5ed1e3a00771 →
0e33da3efad564db82cdc09735b8618973e94c66.

The read-only AssemblyPlan walked every configured export to index its owner,
then walked every export again to make the component inventory and decide
whether it was selected. Record the selected owner in the checked inventory
walk and attach it to the six slot rows after. Full-key equality still chooses
the selected module, selection order is unchanged, and the last configured
owner of the same selected slot/module wins. The same decision still fills
each inventory export's use state; no admitted slot, authority table, versions,
allowed commands/methods or validation order changes. Unsupported slots still
fail through the same first error. No registry construction or execution changes.

./run.sh: **2/2** native tests against the exact extracted resolve/check/export
paths, actual AssemblyPlan and slot/export DTO sources, and the real matching
protocol authority library. Configuration, catalogue lookup, component iterator
and config-file gathering are deliberate inert doubles. **120** byte/error
pairs match, including duplicate selected owners, unknown selections and provider
error, ordered hooks/included exports, invalid slot priority, and check order.
A fixture initially expected "last" for a case whose later owner sorts as "later";
corrected fixture only. ./typecheck.sh separately compiled the exact changed
component builder and slot-attachment block against the actual warm Core
AppConfig, ProcessComponentConfig and assembly DTO types with rustc
--emit=metadata; no linking. Relevant public shape source matches fresh pin.
No full Core, Portable, or live configuration publish test.

4,104 exports in a wide inert inventory: export visits **8,208 → 4,104**,
gross Rust allocations **4,111,850 → 3,731,994 B** (37,736 → 37,055 requests),
incremental peak **3,522,210 → 3,142,192 B** in the isolated read-only plan
build. No end-to-end application performance claim. No publication.

Применение: git am 0001-core-assembly-select-owner-in-one-pass.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 2d1e1b2e2b1cb4b7e9e92c02be9c5b098ed938a9
Дерево: 018de4a59cc34fcba167403d862c5d3f826fa44a
Компонент комплекта: core
