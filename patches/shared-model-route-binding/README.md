# Core: one source for model-route fingerprint inputs

Core base: `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

Both profile last-used preferences and exact per-session model preferences
independently gathered the provider's route config and matching component
execution identities. Both now get those inputs from the existing AppConfig.
The owning configuration keeps the provider filter and component order in one
place. Nothing from the UI or provider catalog is moved into configuration.

Each preference still constructs its own hash tuple and applies its existing
invalidation and restore policy. No migration, path, digest format, admission,
metadata validation, access, or catalog compatibility change. The separate
policy question in Dot #140 is not addressed here.

Apply with `git apply --check core.patch` then `git apply core.patch`.

Optional A/B: run `python verify-fixtures.py` in a disposable directory containing
source checkouts named `before` and `after`. Set `ROUTE_PROBE_PATH` to the same
absolute path under an existing local directory (the file need not exist).
In each checkout run `python scripts/test.py -p proteus-core --lib
route_binding_compatibility_probe -- --nocapture` with the usual test bindings.
Sort and compare lines starting with `ROUTE_PROBE `. The script modifies only
test files in those checkouts. It does not launch any configured component.
