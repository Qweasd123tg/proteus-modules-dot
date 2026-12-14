# One request lookup for SDK render acknowledgement

[Patch](../../ready/0247-extensions-share-render-ack-request-lookup.patch).

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. Production +22/−28 (−6).

Resolve the active render request once for its output status and wire ID. Keep typed roots counting as delivered even off Content, and keep the raw path's existing surface/owner requirements and existing no-ACK wire. Patch #0219 is optional; both application orders and reversals were exercised.

Five exact hunks across three SDK files, round-trip checks. Four baseline and candidate SDK configurations (with/without #0219): each 112 tests without the HTTP feature and 125 with it, excluding five network tests. Eight executable variants including both feature modes produced identical stdio replies for 27 independent runs per variant (378 render cases, seven surfaces; 124,499 bytes of output per variant). Rust 1.95.0 and synthetic extension, no full Cargo release or GUI. No RAM or speed claim.
