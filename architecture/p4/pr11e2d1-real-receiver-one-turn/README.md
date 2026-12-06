# P4 / E2d1: One selected turn on the real cutover receiver

This is a synthetic, privately admitted native witness. The existing
E2c2 coordinator commits the owner. The trusted fixture independently
retains the source journal, full UUID and exact receiving coordinates.
Core then uses the established private Conversation writer against that
very receiver, not a newly created carrier. The one-admission fixture
uses the same permission mode with its separately pinned local model and
workflow. It does not amend the original installation profile or derive
a write grant from an ordinary history response. The protected old-alias
read route is unchanged and still read-only.

The Core patch is test-only, on E2c1 Core
`89423f2d1dadbd37396c19bca39417d8cf4d9f31`. Run the compact Unix
private-conversation libtest; the E2d1 test is enrolled without the
older sqlite-fixture link cfg. The two Modules test patches apply to
the complete E2c2 test tree `8368ecb463a575a18933e5cb65ba4afc25f7e9c4`.
Keep the existing E2c1 owner-reader worker, old AR Conversation writer,
and local reference model pinned. The selected writer and physical wire
formats are the unchanged audited v1 implementation; no new writer
binary is manufactured in this pass.

On the cold side an independent controller snapshots the exact closed
receiver while its lock is held, normalizes only a separate SQLite copy,
and verifies all logical rows and blobs byte-for-byte. A fresh Modules
process checks the independently captured owner/terminal body and both
digests, exact current head, one opening and one terminal. No writer is
opened for the cold check. This is not restart of a second Core, a
public installer command/default product flow, real data migration,
arbitrary attachments or a full application cutover.

Native results: both original formats (JSONL and SQLite) preserved
the two original messages and appended exactly one new pair. An attempted
second admission did not produce another append; the exact receiver was
closed before verification. Both cold images contained the accepted
terminal at receiver sequence 1/history revision 3, matched the
independently retained receipt, and had no pending attempt. Stock
journal, Control, stage and ordinary sibling were unchanged. The
SQLite receiver never borrowed a legacy writer.

Core result tree `860704fa67432f42ca912c006ea4065063ded97c`;
Modules fixture result tree `1fba39133254f2595064f5225cb1ef250aa34d22`.
See check-write.py, check-cold.py and their native receipts for the
pinned artifacts. Run the writer controller first on a disposable
owned root, then pass its retained report and SHA to the cold
controller. No output should be interpreted as proof of ordinary CLI
startup, Desktop, real profile continuation, or the full P4 gate.
