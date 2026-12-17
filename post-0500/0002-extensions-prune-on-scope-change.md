# Extension SDK: prune parked sessions when window membership changes

Source: Proteus-harness/Proteus-desktop-extensions @ b0acc18c00532a36908207d223334a3c6ecafa30. Git apply and full reverse verified on this head. Modified tree: 6375d1f7fd4edb1b839c1fec0b8ac569d8b4877f.

Normal stream frames no longer run a full reachability scan for parked SDK sessions if live windows and their session routes did not change. A failed frame does not consume the pending prune; the next successful frame prunes abandoned routes. The separate lifetime of extension instances is unchanged.

Tests: 145/145 SDK library tests with default features; the failure-then-success regression also passed alone without default features. Isolated reviewer state model: 650,000 equal transitions. Not a Desktop-level FPS or PSS benchmark.
