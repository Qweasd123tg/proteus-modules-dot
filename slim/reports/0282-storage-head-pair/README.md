# 0282-storage-head-pair

[Patch](../../ready/0282-storage-share-catalog-head-cache-publication.patch).

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. Production +15/−21 (−6). Use the existing one place to cache both prefix and summary together across four paths. Preserve prefix-before-summary, clone-after-prefix where the summary is borrowed, separate audit-only prefix/managed-only summary paths, and independent expiry/eviction. No durable formats or writes changed.

Five exact hunks. 3/3 per side in focused native Rust comparing 3,183 trace rows, including two LRU oracles, controlled cancellation and real temporary sidecars of both kinds. Opaque fixture markers stood in for journals, and the full worker and opening real histories were not tested. Exact apply/reverse independently checked on the base; previous five storage patches were also checked by the fixture, not the entire Dot stack.
