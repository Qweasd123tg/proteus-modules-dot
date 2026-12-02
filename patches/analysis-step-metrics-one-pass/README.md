# Accumulate Analysis totals in the step projection

Upstream: `Proteus-harness/Proteus-desktop-extensions`, base `c0c9bfae5991936dbab765b518285859a363159b`.

**Remove:** The full second walk over steps to build the turn summary. The page already classifies step status to render its list; it now passes that classification into the shared metrics accumulator while visiting all steps. The summary consumes those totals instead of re-reading steps for counters. The existing step-selection scan is separate and unchanged.

**Keep:** Metrics rules remain in Analysis facts, notably the difference between an actual failed step and a missing result. Totals cover every step, independent of filters and the 400-row rendering cap. Preview uses the same accumulator without building the interactive list. The API, widget primitives, polling and persisted reports do not change. No wall-time/RSS claim.

**Verify:** 19 native checks passed (`cargo test --locked -p extension-analysis`), 3 standard and 8 targeted wire frames matched byte-for-byte between the two installed builds. Targeted fixture includes 480 steps with failed hooks, failed or missing models, missing tools, and filters. Both patch directions checked. To emit targeted frames: `python3 verify-step-metrics.py EXTENSIONS/tests/wire.py STAGED_PACKAGES/analysis`.
