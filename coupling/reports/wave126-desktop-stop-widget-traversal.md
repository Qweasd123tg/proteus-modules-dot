# Desktop: stop a boolean widget-tree query when its answer is known

Base: Proteus-harness/Proteus-desktop e2613999c700290733060a9b447d72742e519c57; audited against Dot a6f1a9d011565956ceac8747a7c95bb5e317f410. The two consumers are read-only: checking if the current widget tree is ready, and finding a focused search field before the outer popup handles Escape. Previously either query completed a full preorder traversal even after the first unresolved widget or focused search input. The common Node traversal now supports a short circuit. Existing all-node visitors keep their pre-order and borrowed-reference semantics, including nested tabs, sortables and settings controls. No parser/validation change and readiness still depends on actual text state. No GUI event, whole-app time, RSS or FPS measured.

Pinned Rust 1.100.1, direct compilation of the old and new traversal functions with inert enum variants for every container: 3,584 differential prefix/order/short-circuit checks passed. With 5,000 nodes and the first child matching, 5,000 vs 2 visits. The all-node visitor kept identical pre-order addresses. rustfmt, git diff --check and git apply --cached --check passed. Full Native Desktop, production input events, PSS and FPS were not exercised.

Patch SHA256: 489becc430c48e56b001bcd49909997afa95618a57d423aa79b1e2361cd22466.
