# 0278: Share the Workflow test handshake

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0278-tests-share-workflow-fixture-handshake.patch). Tests only +32/−44 (−12). Three test processes reuse the same Workflow v1 initializer; two also reuse the same Assistant fixture. The new neighboring workflow_fixture.py belongs to the patch. Detached/recursive examples keep their different checks and behaviors.

Exact forward/reverse including the added blob. Real test scripts under isolated Python with a synthetic localhost-free stdio host: each side had 42 handshakes, 56 invocations and 108 callbacks; all 414 frames matched after normalizing generated UUIDs. Includes rejection, cancellation, stale checkpoint/revision, lost acknowledgement and malformed host replies. Rust integration tests were not run in this comparison.
