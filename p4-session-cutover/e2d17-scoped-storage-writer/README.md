# P4 / E2d17: An exact storage operation returns only a confirmed prepared turn

This is an internal storage slice for a bounded prepared text turn. It is not
ordinary model execution, a public request, or an installed route. The caller's
selected session and the storage mutability admission are distinct. Read-only
observation and saved lookup do not themselves authorize a write.

A fresh prepared turn uses the existing receiver/stock ordering and reserve,
records the expected terminal inside the real Finish callback and commits
once. It returns success only after matching that receipt to the exact
persisted pending terminal and promoting it under both fences. It does not
retry Finish, select the newest session, or promise recovery after interrupted
publication. An error is not proof that no disk state changed.

The scoped capability comes from the existing exact offline cutover, not from
opening a reader or being given a path. It is not reconstructed across process
restart and grants no model permissions. The fixture authors both text
messages before opening the receiver; no provider is launched. Historical suffix
turn IDs are checked alongside message/part IDs to preserve projection identity.

Apply 0001 to Modules `35d9b739691a4253fcb229935333e40b214c27d5` to reach
`8eb4fdb67df8c5b04ba8842dad451f0ee4a9f086`. Optional 0002 extends the existing
E2d13–E2d16 fixtures with 0001 applied (tree
`d778e36c50d608edfb466153fa7aa30d3947edd8`) to
`24b6a8c4d1e8818425c47e202474370de87b8e3d`.

The exact library and native test binary built. Eight focused tests passed.
The two new witnesses exercised one operation for both follow-on turns
(V2→V3→V3), on independent original JSONL and SQLite donors, comparing all
eight messages, exact UUID/revision, and persisted terminal after each reopen
without supplying a receipt to the reader. Each also wrote/reopened a different
untouched sibling using its ordinary storage API and verified unchanged original
donor journal bytes. This is not an end-to-end Desktop or ordinary profile run.
