# P4 / PR11bb: Verify the receiving writer while the old writer remains fenced

The prepared bundle is not an ownership decision. The new private path
consumes the verified BA proof under the real old slot lock and creates a
fresh, isolated SQLite receiving log. It keeps the same public session ID,
base history revision and base seal, but mints a separate scope, log ID and
generation. It then reopens the receiver with the existing exact
`open_quiescent` check: no pending or terminal records and sequence zero
at the inherited history revision. Both physical leases are held before a
guard is returned, without exposing its writer or granting it admission.

The warm native test checked both locks with independent file descriptors,
released the guard, opened the exact receiver, then reopened the old chat
through its stock storage. JSONL and SQLite preserved the same old history,
generation and revision. Three other BA checks remained passing. See the
[native receipt](checks/native-check.json).

Apply [the patch](patches/01-verify-receiving-writer.patch) after the exact
BA Modules tree `2510d467260992093aa99ad3b7426c4c910113aa`. Build the
`session-storage` libtest using the existing coordinated AV/BA overlay;
run the exact test names in the native receipt.

Nothing publishes a new owner or changes an ordinary launch. No turn has
been written or opened from Desktop. The next implementation is the
[durable owner decision](next-cutover.md), not another inference from the
mere existence of a destination file.
