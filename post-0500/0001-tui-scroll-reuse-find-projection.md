# TUI: reuse the pinned Find rows during window-only scrolling

Source: Proteus-harness/Proteus-tui @ 203dce37f2de09e64556bd97d389bcc216173b83; source tree 6ffef7d24f31a2ffc51d5b9f90362b48ebe8d5c3. New tree after apply: 3ea7dd3aeef40788073896fcfe89ef25474ea692. Apply and reverse verified against the exact upstream commit.

When scrolling reuses the same transcript projection, pinned Find rows already belong to it: skip rebuilding the set of every projected row and rescanning all rows to reconcile them. New projections still validate pins and update changed pinned content. This only affects scrolling with retained Find pins; it does not imply an app-wide PSS or FPS gain.

Checks: 4/4 native TUI Find tests — bounded transcript, long navigation, plugin-fence count stability, and unmount on query change/close. Independent isolated transition model: 3,980,168 equal states. The 50k-row example is an operation count, not a benchmark: roughly 100k whole-list key visits avoided per affected window move.
