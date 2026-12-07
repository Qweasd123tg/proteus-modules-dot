# P4 / E2d21: One selected Core store without starting the configured legacy writer

An independently admitted selected writer can use the normal configured
Core assembly while keeping the ordinary storage declaration intact. This
does not construct the default storage factory under the selected mode.
Without that explicit storage selection the ordinary factory path is
unchanged. The read-only startup remains separate and cannot use this path.

The native witness uses the existing normal selected-turn execution and a
fixture-owned storage port, with a factory canary for the ordinary slot.
It does not re-admit a production writer on restart or connect the normal
runner to the real migrated Modules writer. It does not broaden the
profile, existing policies, staging limits, permissions, HTTP or default
CLI selection.

Core production patch 0001 applies to E2d20 tree
`e0bb902031b9ff4516e89be443b5014dc4ea9393` and yields
`2e5b57dd021f61e392adfc2c0cd354109bdea4eb`. Optional witness 0002 yields
`b3908302e9f0771e562778e02e13debd4bb2517d`. Modules are unchanged.
Only the test-only producer can select the explicit writer variant today.

Five native Core tests passed. With the same storage ID declared, an ordinary
assembly called the canary factory once. The selected assembly retained that
declaration, left the factory at zero, and ran one normal fixture model turn,
including the expected Open, context/model facts, checkpoint and Finish.
Existing selected startup refusals and immutable read still passed. The normal
control reached a canary, not a real legacy write. The operation records went
to the fixture storage port, not a production migrated database.

Separately, 0003 is a test-only import of std::sync::Mutex that removes the
E2d19 auxiliary Contracts test compilation blocker. The focused confirmed
reader codec test passed on E2d20 with that one-line test overlay, and the
Protocol private-family test passed with its feature enabled. This does not
claim the full suite.
