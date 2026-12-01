# Usage: move model choices directly into their widget

Extensions base `0e23516704766f4eeed6b881172f91ef7ebafec7`.

Pass the model option iterator to the same SDK `select_owned` constructor
already used for periods. The intermediate list and the copying of its
owned labels and JSON values are no longer needed. Selection, choice order,
labels, model grouping, pricing and transport are unchanged.

Apply with `git apply --check extensions.patch && git apply extensions.patch`.
`cargo test --locked -p extension-usage`: 18 passed. Old/new worker ZIPs
matched three routine decoded frames and two raw frames on 2,049 synthetic
requests, including selecting a model. For the latter test use
`python verify-usage-model-select.py PATH_TO_TESTS OLD_USAGE_DIR NEW_USAGE_DIR`.
No elapsed-time/RSS claim.
