# 0243: One rule for the completed-turn footer

Base Desktop `9977b679a4698a017e2c0a22aefffc0d2ac96d48`, same `stamp.rs` source at `73c1f9e5`. [Patch](../../ready/0243-desktop-unify-turn-footer-scan.patch).

Rather than switch to a different loop depending on whether time or copyability is found first, scan the visible history prefix backward and collect both facts. Keep the existing early exits, metrics ownership, hidden-row boundary, and fallback for a clipped page. Production: +19/−40 lines.

The result is the exact tested source blob `82ec14acae50a80d0d741d6aaa336a1f35cbfa3b`. The two complete functions, compiled on Rust 1.100.1 with synthetic entries, matched each other and the independent reference in 4,293,966 cases, including 72 with up to 50,000 rows. Also checked callback indexes and object identities, streaming/incomplete tails, invalid end indexes, and retained metrics. This did not run GPUI or measure FPS or memory.
