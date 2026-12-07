# P4 / E2c2: Confirm the exact offline ownership cutover

The private Modules coordinator checks the independently selected slot,
full UUID, workspace, released generation and prepared receipt against
the fenced original. It stages and re-verifies the receiving genesis and
records the new owner through the existing atomic stock Control ledger.
Success returns only after both physical locks are released. The caller
must not infer either owner or retry the ordinary path from an error.
This operation is compiled into private/offline-capable Modules with
private-owner-resolution, but not wired into normal requests, CLI,
Desktop or any new environment selector. Its root directory inputs
are from a trusted offline installer, not arbitrary client paths.

Apply 0001 to Modules cc43cb249861acc9559c63f9d2f965218ecfbfea for the
standalone production library. It builds as a non-test Unix library
with private-owner-resolution (tree 365713940913c2981eb91c0eabbfe87da2a86ab9).
For the native witness also apply the previous E2b and E2c1 test-only
Modules fixture patches, then 0002 and 0003 (test tree
8368ecb463a575a18933e5cb65ba4afc25f7e9c4).

A direct native test passed on JSONL and SQLite: wrong UUID / receipt
cannot publish, valid publication preserves the original ID and every
history entry, the source journal bytes are identical, both locks are
available when the call returns, and the original write path closes
only for the migrated chat. The existing owner-resolution regression
also passed. Two separate test-only fixture processes received confirmed
acks from the real coordinator; the unchanged exact E2c1 Core and worker
then returned the preserved chat via protected HTTP, 10 reads per
backend. The fixture's temporary profile/records are synthetic. The
stand retains existing lock bookkeeping and no user data was migrated.

Use check-producer-http.py with the three earlier controller paths,
the new Modules fixture and the unchanged E2c1 Core/worker, all pinned.
No new public endpoint, product caller, writable continuation, portable
build or Desktop run. P4/PR11 is still open.
