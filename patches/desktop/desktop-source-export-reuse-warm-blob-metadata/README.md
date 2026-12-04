# Reuse the first Git blob-size answer in a warm source export

Desktop base: 80b2900c514c694345208111067547eba3a7893a. The first ordered Git batch already reports object types and sizes when no object is missing, so do not construct the OID list or run that same batch twice. If anything is fetched, take the same new metadata batch as before. Payload/header/bounds/type/order/EOF checks and publication are unchanged. No Git checkout filters, builds or installs have been added.

Four existing native export tests for normal revision/subtree/modes/symlink/budget/existing-directory behavior passed per side. A real local file:// partial-clone fixture checked duplicate object IDs, warm cache and a verified missing object before export. Four A/B pairs, each with one real cold object fetch and three warm exports: the 12 warm exports saved 12 batch checks, cold fetch count unchanged. Warm medians 205.52 to 163.73 ms; cold 246.45 to 247.63 ms with overlapping ranges. Results cover an isolated catalog export only, not a full Desktop build. No network repositories used.

Применение: git am 0001-desktop-source-export-reuse-warm-blob-metadata.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: 0f1b78d788b9c1869437beafbf7843df39a6e488
Дерево: b7274b41e4296dbd1ca52d7223299f74d9ec0584
