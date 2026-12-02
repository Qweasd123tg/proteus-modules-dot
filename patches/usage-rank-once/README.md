# Compute Usage sort metrics once

Upstream: `Proteus-harness/Proteus-desktop-extensions`, base `c0c9bfae5991936dbab765b518285859a363159b`.

**Remove:** The separate eligible-row list and known/unknown partition on explicitly sorted Usage views. The old comparator repeatedly read JSON fields and recalculated price or other selected metrics. The report now produces one ranked list directly from the existing filters. Each eligible request gets one metric; the stable comparator reads only those metrics.

**Keep:** Oldest-first defaults borrow the existing scope as before. Stable ties preserve source order, unavailable metrics stay last and preserve their order, and floating-point comparisons keep their exact total order. Tariff arithmetic, summary totals, query matching, pagination and extension wire format remain unchanged. This is a reduction in metric evaluations on sorted views, not a claim of lower RSS or measured end-to-end latency; a ranked row retains a numeric key until sorting ends.

**Verification:** `cargo test --locked -p extension-usage` (19 passed); exact old/new equality for 3 standard wire frames plus 10 targeted frames over 65 synthetic requests, covering all sorts, query, filters and a second page. Patch checked forward on the base and in reverse at the candidate. To emit the targeted frames for either staged build, run `python3 verify-sorted-wire.py EXTENSIONS/tests/wire.py STAGED_PACKAGES/usage`.
