# Git graph: distinguish a pending inspector read from a real error

Base: Proteus-desktop-extensions `6f23f0b9a5869b7169700625abc564a4984efad1`. Dot inventory: `8a6140c4572b6af7733f833ff44c0d827c832b8c`. The preceding HEAD/parent cache change is in history.rs, not this inspector; this patch applies directly, without that change.

Selecting an uncached commit in the graph previously rendered a red danger text «Загрузка…», as though fetching the details had failed. It was the normal SDK HttpPending sentinel returned by a deferred GET. The inspector now uses the existing loading widget solely for that typed result, keeping both the graph and close button usable. All real failures still use the shared danger text. No new widget, required feature (widgets.status.v1 already required), read, cache, timer, command, or protocol change.

Checks against the exact Git package:
- Native Rust 1.95.0, shipped dependencies and SDK, direct rustc in test mode: stock 81/81; candidate 81/81. No workspace-wide Cargo build.
- Shipped tests/wire.py ran for the native Git process on protocol 4 with the stock loopback HTTP fixture. The added pending-inspector assertion fails against the stock executable (text/danger) and passes against the patched one. Existing exercise passes on the matching stock tree as well. No real repository, Git mutations or external server.
- Additional read-only differential fixture: 6 isolated protocol-4 child processes (stock/fixed × successful response, HTTP 404, close before response). An event holds GET /workspace/commit until the pending view is observed. In all three, exactly one such GET plus one each /workspace/log and /workspace/changes/refs. Initial full graph, graph and close affordance during wait, and full settled view trees are equal between versions except the one intended pending node. On 404, the actual error stayed red; closing while pending kept the graph open without reopening the inspector after release. No real UI frame, GUI/GPU, FPS or product memory measurement.
- Patch forward check with whitespace errors rejected, reverse check on candidate clean.
