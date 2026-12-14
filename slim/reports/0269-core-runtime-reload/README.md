# 0269-core-runtime-reload

[Patch](../../ready/0269-core-remove-unused-reload-settings-forwarder.patch).

Base Core `67be9d73c1344135ec857bf2859345179a103679`. Production +3/−19 (−16). The only caller of the private settings forwarder always passed None for both settings. Call the same commit entry directly with identical arguments. The commit body and public async signature are unchanged; three AppServer paths already went directly to the commit.

One exact hunk and source reversal. Focused Rust A/B used the entire reload.rs, real epoch/snapshot/report types and Tokio locks, with fixture config/storage/tools/commit. All 496 cases matched in three paired runs, including competition, cancellation while waiting, drop order, and propagated errors. No whole Core, actual process reload, or app performance claim.
