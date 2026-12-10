# Context: search only eligible donors when fitting tiny categories into the 96-cell map

Exact Extensions `ae71d632df28529516de7e886ac72f80bac494a1`, checked against the ready inventory at Dot `b0219cf73592dc5051aad9453a52bb4c826ab4dd`. Only the Context extension's internal map allocator and its test change.

When a tiny positive category receives zero cells from rounding, Context tries to give it one cell from a larger category. Previously every transfer searched the whole category list, including zeros and ones. Only categories starting this phase with at least two cells can ever donate: a recipient gains exactly one. On the first such transfer, compact the already-allocated remainder buffer in place to that candidate list. Later transfers still choose the current largest donor, breaking ties by original index, not by the order left by partial selection. No new persistent state or allocation, and the ordinary no-transfer path does not create or filter candidates. For just one transfer the new filter is an upfront cost; multiple transfers amortize it.

## Evidence

- Rust 1.95.0 native unit tests **9/9 → 10/10**, including explicit tie priority and exhausting the donor pool.
- Actual helper before/after: **132,574** differential vectors (exhaustive lengths 0–7 over four weights and six grid sizes, seeded mixed weights, sparse cases up to 4096 categories). All 2,377,548 bytes of encoded cell counts matched.
- Two actual, uninstrumented protocol-4 Context executables; deterministic loopback API, 24 popup roots, 1–1024 synthetic categories, two large donors, fractional weights and reversed order. All **347,540** emitted bytes matched; 24 GETs per executable, every map has 96 cells.
- Source-instrumented helper, 4096 categories/one dominant: **393,216** donor key evaluations before; **4096** one-time eligibility checks plus **96** donor key evaluations after. For 8 categories/one dominant: 56 versus 8 + 7.
- Uninstrumented helper, direct rustc opt-level=2, seven alternating time samples per binary on this host (median whole loop): 250 allocations of a 4096-category sparse map **171.10 → 6.61 ms**; 70,000 allocations for eight mixed categories **8.34 → 7.17 ms**; 160,000 allocations of an even, six-category map **10.49 → 10.44 ms** (no meaningful difference). Includes vector creation in the helper, not output serialization or network. The sparse case is a stress fixture, not typical data or measured FPS.
- Forward and reverse `git apply --check --whitespace=error-all` pass. No production traffic, Desktop, GUI, PSS, full workspace or portable build.
