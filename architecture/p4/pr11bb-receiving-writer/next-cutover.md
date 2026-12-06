# P4 boundary after a verified receiving writer

The old slot lock and new RecordStore slot lock are independent. Acquire
old before new and release new before old during preparation. No reader,
client argument, prepared bundle field, or receipt digest may turn those
facts into authorization. Creation of a zero-tip log does not give it the
right to receive a turn.

The next implementation should use the existing old slot Control as the
single durable decision record, not a parallel activation file. One atomic
decision needs to bind checked old session/slot/generation/revision and both
sealed artifact roles, the effective authorized profile, and the exact
quiescent receiver identity. Preserve the original data. Deliberately
review AcquireWriter, physical delete/recovery, and the catalog: old
mutations must not run after publication; unaffected entries must remain
unchanged. Old version behavior for unknown Control fields must be tested,
including its catalog skipping errors. A failed sync after rename is a
verification question, not permission to fall back to the old writer.

The production launcher should obtain a checked match from the storage
owner before ordinary preference resolution. No generic routing API, no
unchecked environment issuer, and no clearing a normal loaded profile's
storage selection. Match the old public identity without opening it as a
filesystem path on a client's request. If an explicitly selected migrated
chat cannot open, surface its failure rather than opening a different chat.

The useful acceptance run is a real native CLI owned by Desktop on an
isolated saved tab: load, fetch the existing image, send one local test turn,
normal exit, cold reopen and see exactly one append. Current BB work is
only preparation and cannot claim any of that yet.
