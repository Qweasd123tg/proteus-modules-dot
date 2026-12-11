# A tab's actions share its immutable target

Desktop 9b15dcc52eb2b99ae7720e26ad57788f4e3c9469; SHA-256 54f64059ae15d914db4f9889e43d32866833775594d7cb53688802b5f2f85f2b.

Each resident tab's popup menu already owns its immutable ID and pane. Its render path nevertheless received the same pair separately and allocated four independent String copies of that ID for drag, click, close and middle-click, plus a fifth for its prepaint bounds callback. Use the immutable GPUI SharedString already owned by this menu, also for prepaint and the DraggedTab payload. This does not pool tabs, labels, permissions, menu state or views. The source menu and its existing action snapshots remain per-tab/per-pane. The three call paths (ordinary, leaving animation, and drag gap) previously passed the same IDs and panes they provided to the menu constructor.

Native controlled check: pinned published gpui-pre-shared-string 0.3.16 and smol_str 0.3.6 source archives checksum-matched the Desktop Cargo.lock. Compiled the real SharedString implementation with cached ancillary dependencies. Rust fixture extracted production menu/drag members, construction and ID captures, with inert capture holders/recording Workspace rather than graphical windows. Before/after 3/3 tests, including 90 stale/current/other-pane ownership checks, plus 36 invocations of the exact click/double-click/close/middle-click bodies. Covered pinned and preview flags, raw UTF-8 IDs and original/replacement targets; no actual windows or compositor run. All three render call sites are updated; normalized rustfmt and git apply --check --whitespace=error passed.

Synthetic simultaneous heap requested for just these identities:
- 64 resident unpinned tabs, 100-byte IDs: **39,680 → 7,680 bytes**, 384 → 64 allocation requests per capture pass. Same mix with all pinned: 26,880 → 7,680 live bytes; the old close captures were discarded in that path.
- 64 short 8-byte IDs: 2,560 → 0 live heap bytes (the GPUI value stores them inline).
- Stress-only: 128 × 512-byte IDs: 395,264 → 67,584 live bytes. Clearing these fixtures returned their ID allocations in both versions.
- 1,000 sequential clones of one 100-byte drag ID: 100,000 → 0 additional requested bytes. This isolates copying the ID, not all work per drag event.
No hot rendering/worker/cache semantics changed. Figures exclude the rest of the GUI, aren't whole-app PSS/FPS, and the fixture sizes aren't usage telemetry. This corrects redundant ownership, not a major cold-history bottleneck.
