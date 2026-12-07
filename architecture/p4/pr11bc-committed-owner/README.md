# P4 / PR11bc: Commit one owner record under both real slot locks

An isolated test-only handoff now writes the committed owner into the
original slot's existing durable Control file, after rechecking the prepared
pair, original identity, receiving zero tip and synthetic profile expectation.
It does not publish a second sidecar or rewrite the old history.
An ambiguous write error is never interpreted as permission to go back to
the old writer; the helper must recheck exact bytes and directory sync or
report the outcome as indeterminate.

A fresh storage instance refuses the old writer of the marked conversation
and the specific receiving SQLite log reopens at its verified tip. The old
journal bytes and previous ledger fields remain unchanged; a separate
ordinary sibling can still open and write. Five exact native tests passed,
each across JSONL and SQLite. The strict older-shaped ledger decoder refusal
is a source-shaped compatibility check, not a run of an old shipping binary.
This case did not test old catalog display, previous pinned read handles,
disposable cache writes, completed historical deletion receipts, the real
launcher or Desktop. **An ordinary launch cannot yet perform this handoff.**

Apply [the patch](patches/01-guarded-owner-record.patch) after exact BB
Modules `aa1b3c0673004842d5443bc41c5b64a9118189c6`. Build the
`session-storage` libtest with the coordinated BB dependency overlay and
run the exact test names in the [native receipt](checks/native-check.json).
The [next-launch notes](next-launch.md) describe the remaining decision
boundary and the fail-closed path.
