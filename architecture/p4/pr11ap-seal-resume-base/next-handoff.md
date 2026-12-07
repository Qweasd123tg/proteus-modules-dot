# Acceptance after the private SQLite base

The existing base proof retains its expected stage identity and seal outside SQLite for verification. It never trusts the database's own claim to be the intended destination. A genuine process restart needs an independently trusted, persistently recoverable receipt; this patch does not issue that authority.

Use the verified base at the existing Core selected-conversation constructor that consumes the typed resume state and checks its etag, original cutoff, configured owner and current writable tip. The immutable base seal remains stable; the expected writable tip changes with accepted turns. Do not drop the user's old storage selection or infer a replacement from a basename. Keep the exact profile, role selection, canonical working directory and direct-child transport alias in the internal mapping.

Prove on an isolated input: no donor directory available, the actual selected runtime opens the same canonical conversation, records one new turn, and a fresh process reads it exactly once. Then verify what must still survive (nonempty model-context/usage, interrupted turns, historical audit facts, auxiliary assets and process shutdown) before writing any authoritative marker.
