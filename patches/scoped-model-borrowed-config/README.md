# Core: borrow the scoped model configuration through apply and persistence

Base Core `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

The caller owns the scoped selection across its apply/restore transaction.
Validation and metadata writing only need to read it. They now borrow it on
both the in-place selection and reassembly paths instead of cloning the
config for the in-place attempt. Restore also borrows the original ModelRef
for its fallback checks.

The configuration can no longer be accidentally cloned through its private
type. Reload still owns the ModelRef and reasoning it publishes. Locks,
detached request ownership, metadata size/serialization, exact admission,
catalog failure handling and versioned deletion are unchanged.

Apply with `git apply --check core.patch` then `git apply core.patch`.
Together with #1144 both application orders give the same tree. Native
`python scripts/test.py -p proteus-core --lib`, with real fixture workers.
No time or memory measurement.

818 native Core tests passed (3 ignored), including cold fallback and the
stale-profile veto. All 13 scoped-model tests passed together with #1144.
Strict forward and reverse apply passed.
