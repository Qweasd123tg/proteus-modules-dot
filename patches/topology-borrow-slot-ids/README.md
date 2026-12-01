# Core topology: deduplicate slot IDs before taking ownership

Core base `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

The topology projection owns its output rows, not the input catalog. Previously
it allocated an ID string for each entry before discarding duplicates. Keep
borrowed IDs through the existing deterministic set and allocate only each
final row's ID. Tool pseudo-slots, display ordering, active modules, defaults,
configuration/validation and all wire types remain unchanged.

Apply with `git apply --check core.patch && git apply core.patch`.
Native: 819 passed, 3 ignored. `python scripts/test.py -p proteus-core --lib` with its usual
reference and session-storage fixtures. Coverage includes the real HTTP
topology route and a 1,027-entry repeated-slot fixture. #1160's text-render
patch also strictly applies afterward, without runtime composition claims.
No measured latency or RAM claim.
