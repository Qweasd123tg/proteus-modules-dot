# Refresh resident prefixes without copying their locator

Target: Proteus-modules `da2899f32b4f15811c509d261d78d6f4717ea643`; lockfile Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Background: Dot `d04e271c5a3ba06a00efd047d62bf4042601156c`, #0363 already shares the resident map/eviction-queue key via Arc. This patch is separate: four prefix *writers* were still cloning the descriptor's string before finding out that the key was already resident. Lookup-only hits were not making this copy.

The private cache accepts a borrowed or owned locator. Prefix writes borrow it; on a miss the cache makes its own key; on refresh it keeps its existing Arc. Summary writes still transfer their owned locator. No new cache, refcount shared across threads, external format, authority, stamp checks, or eviction-policy change. Existing reads are untouched.

Direct Rust 1.95.0 tests against both pinned source trees: 3/3 plain each; 4/4 metered each. Compiled the actual CatalogCache methods, remember/load/publish code and final prefix-write statements from the durable-hit branch, PrefixCache/DTO layouts and locator encoder; checked serde, serde_json, uuid and anyhow versions against Cargo.lock. Synthetic durable::load/save boundary and in-memory State; no actual disk I/O claimed. Exercised 10,000 reproducible updates/removals/lookups against a separate map/queue oracle, the stock 1024-resident refresh-and-evict assertion body (synthetic seed in place of backend fixture), and combinations of audit mode/inventory at publish and durable hit. Map values, retained key identity, saved/not-saved behavior and eviction order matched expectations.

256 consecutive calls to the actual State::remember_catalog_head, one already-resident prefix, inputs prebuilt outside allocator interval:

| Synthetic locator from production encoder | Allocation/reallocation requests | Cumulative requested bytes |
|---|---:|---:|
| 133 bytes | 1,280 → 1,024 | 207,360 → 173,312 |
| 1,574 bytes | 1,280 → 1,024 | 945,152 → 542,208 |

Starting instead with an empty cache saved exactly 255 allocations in both cases: first admission must acquire an owned key. Remaining copies (e.g., the cached summary key, prefix value and stamp snapshots) are not claimed removed. These are allocator counters for cache updates, not process RSS, startup, or elapsed-time benchmarks. No full Cargo suite, product worker, IPC, portable build or Desktop run. rustfmt and forward/reverse git apply --check passed.
