# Plan preview: remove synthetic tool payload

Extensions main: `0e23516704766f4eeed6b881172f91ef7ebafec7`.

The presentation code owns this static example. Before: preview → synthetic
JSON tool call → real history parser → owned Snapshot → renderer. After:
preview → static typed step slice → same renderer. The normal popup passes
its existing snapshot's steps; badges and cached and current plan history
still use the original model, its tool decoder and the same API boundary.
No JSON format, manifest, dependencies, choices or process lifecycle changes.

Apply: `git apply --check extensions.patch && git apply extensions.patch`.
Native: `cargo test --locked -p extension-plan` (19 tests). Package with
`python package.py --package plan --output DIR`, extract into a plan package
directory, then run `python tests/wire.py --packages ROOT --wire` or
`python verify-preview.py OLD_PLAN_DIR NEW_PLAN_DIR`. Two distinct ZIP
executables yielded 42 identical decoded protocol messages and one
identical raw preview frame. No end-to-end speed or RSS claim.
