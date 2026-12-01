# Core: one validator for saved model choices

Base Core `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

The ordinary last-used profile preference and the durable session preference
use the same serialized `Selection` type, but independently reimplemented
its allowed version, nonempty-name check, and stale binding filter.
The Selection type now owns those checks. The saved binding moves into the
new preference instead of being cloned. No new module or public type.

Still validate version, then model name, then binding. A structurally invalid
record is an error even if stale; a valid stale record is ignored. The file
limit, metadata decoder, path and provider checks, scoped-model restoration,
rollback and reload are unchanged.

Apply with `git apply --check core.patch` then `git apply core.patch`.
The packet also composes with #1144 in either order.

`python scripts/test.py -p proteus-core --lib`: 819 passed, 3 ignored.
The new named fixture also passed with only its test applied to the old
source, and all 14 session-selection tests pass with #1144 applied.
