# Local model choices: read one catalog-cache revision

Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dot comparison `df7b31fe130aff5a4f48c62901f3c9872132b316`. Independent of #0313 (lazy local fallback), #0428 (shared catalog storage), and #0565 (deduplicate preload names). The first two are already present in this Core tree; this patch also applies after #0565.

When presenting active model choices in Local/Cached config summaries, Core first asked for a fresh discovery and, on miss, separately asked for the last catalog. Each call looked up the provider, derived an identity from the current process spec, workspace and resolved environment, serialized and hashed it, then looked up the per-connection cache. Even a completely empty cache could pay this cost twice. In addition, a concurrent publisher could change the cache between the freshness and fallback reads.

The display now consumes a single cache observation. A positive catalog can be used with or without a fresh timestamp. A newly discovered negative result is authoritative for its TTL (no catalog, not pending). An expired or undated negative, a missing entry and an identity error leave local options visible and the catalog pending. The boundary is still strictly `elapsed < TTL`. In concurrent refreshes the view may observe either revision, but no longer combines two different lookups. No provider fetches or new cache entries are introduced. This is restricted to display: exact selection, picker admission, cold restore, transport and refresh/discovery paths were not changed.

## Verification

The published patch includes one focused cache-state regression (empty plus six age/value combinations). The optional `witness.patch` is test instrumentation, not needed in a production tree. It records calls to the actual process identity builder using a thread-local counter and compares the previous fresh/last expression to the new display method, with a real temp workspace, an inert model binding carrying a synthetic 16 KiB config string, and no worker launch.

Native, local `cargo +1.95.0 test --frozen -j1 -p proteus-core --lib --no-run`; selected tests run serially with reference/session-storage workers and an inert Python model fixture. The three groups cover catalog-cache behavior, in-process HTTP catalog/config loading (including simultaneous discovery), and session model selection/restore. No WAN, GPU, GUI, whole-app memory, latency, or full-workspace claims. A warm positive or negative needs one key before and after. Counts concern the active-catalog lookup, not the whole config endpoint or unrelated disk preloads.

- Exact uninstrumented baseline: **24/24** (2 cache, 5 HTTP config loading, 17 model session).
- Exact uninstrumented published candidate: **25/25** (3 cache, 5 HTTP, 17 model session).
- Candidate plus optional diagnostic counter: **26/26** (4 cache, 5 HTTP, 17 model session). The selected fixture checks the counts from the real process key builder; it does not infer them from timings.

| Active process-catalog lookup | Cases | Key derivations before → after | Result |
|---|---:|---:|---|
| Missing workspace, absent entry, entry without a cached revision | 3 | 2 → 1 | Pending in all three |
| Undated disk snapshot or expired discovery, each negative/positive | 4 | 2 → 1 | Pending if negative, stored choices if positive |
| Fresh negative/positive | 2 | 1 → 1 | Known lack of catalog / known choices |

All nine results matched the previous fallback expression and their independent expected values. A single read does not re-check the operating system if the workspace/environment changes or a transient key error clears between two consecutive lookups; the next request reads the new identity. No process or environment data is logged. SHA-256 of the product patch: `79e5073fd5c6fba09669c78f107641ec1cdf77a2fbe2e244b3759b6d1ab79166`; optional diagnostic overlay: `65f06b80dfc6a51ca32d0d7f3cb7e5db83fe51fd477a3363925bddc7c29105c7`.
