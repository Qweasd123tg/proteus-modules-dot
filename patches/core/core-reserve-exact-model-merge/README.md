# B67 Core: reserve exact capacity for combined model choices

Owner: Proteus Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`.
One file: `crates/proteus-core/src/app_server/config_summary.rs`.
Patch: `candidate.patch`.

The config summary knows how many inactive model rows it will append to the
active provider rows. At this last growth point, Vec's default geometric
growth could double a large active model list even when only a few rows
are being added. Reserve the known suffix length once before the existing
extend. Existing spare capacity is preserved; the empty-active path still
moves the inactive list directly, with no new allocation. Both groups stay
active-first and no row fields are rebuilt. Catalogue discovery, deadlines,
access, model eligibility, failures and configured fallback are untouched.

`run.sh` builds a tiny headless Rust differential probe from the exact source
merge expressions and real pinned ModelOption/Serde types. 2/2 tests.
288 output pairs match wire bytes and expected order, incl. aliases/duplicate
IDs, hidden flags, Unicode descriptions and reasoning options. Each original
donor with sufficient capacity stays the same. Seven extra metered variants:

| Active/inactive rows | Capacity (old → new) | Requested peak above entry bytes (old → new) |
|---|---:|---:|
| 1,500/50, no existing spare | 3,000 → 1,550 | 228,000 → 7,600 |
| 1,500/650, no existing spare | 3,000 → 2,150 | 228,000 → 98,800 |
| 1,500/1,500, no existing spare | 3,000 → 3,000 | 228,000 → 228,000 |
| 50/1,500, no existing spare | 1,550 → 1,550 | 228,000 → 228,000 |
| 0/1,500 or 1,500/0 | 1,500 → 1,500 | 0 → 0 |
| 1,500/50, 100 active slots spare | 1,600 → 1,600 | 0 → 0 |

1,500/50 reserves 220,400 fewer bytes (152 B/row), with the same single
realloc. Allocator high-water is for this merge relative to both inputs
already allocated. It excludes provider work, response serialization and all
other tasks; not whole-process PSS or framebuffer RAM. No timing, full Core,
HTTP integration, or Portable tests. Scratch binary (~892 KiB) unlinked.

`coapply.sh` checks the exact baseline with strict whitespace, both orders with
#1472 + B34 + B54, and the entire B67 queue tree 5a185017126b9… → f99378421222….
No modification to upstream/queue index. No publish.

Применение: git am 0001-core-reserve-exact-model-merge.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 6ca437bebeb68e02fc8cff82f7537a43ac68470e
Дерево: 47e5f38a97ad50e8273f5c91968397e024b74546
