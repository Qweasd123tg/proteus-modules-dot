# Usage: one summary traversal for the period and models

Extensions base: `0e23516704766f4eeed6b881172f91ef7ebafec7`.

Before, Usage accumulated the period and then made a second pass for its
optional model table, evaluating the same tariff again for each request.
Now the report owns both accumulators in one traversal and reuses the cost.
Each accumulator still sees requests in the original order, including float
additions. If the model table is not needed, no group entries are created.
Formatting, ties, display-key grouping (including slashes), unknown price
handling, filters, and request cards are unchanged. No timing claim.

Apply with `git apply --check extensions.patch` then `git apply extensions.patch`.
Native: `cargo test --locked -p extension-usage` (18 tests).
Use separate Cargo targets and `python package.py --package usage --output DIR`
for A/B. Standard wire fixture: 3 matching frames. Focused A/B uses a local
synthetic snapshot of 2049 requests and verifies the model table disappears
under the single-model filter:
`timeout 25 python verify-usage-summary.py TESTS_DIR OLD_USAGE_DIR NEW_USAGE_DIR`.
