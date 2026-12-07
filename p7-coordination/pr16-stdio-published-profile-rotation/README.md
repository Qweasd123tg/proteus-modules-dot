# P7 / PR16: stdio session rotation uses the last validated profile

Before, a new logical session in the same process took the profile
recorded at boot, even after the server had already published a valid
change. After checked old-owner stop, read the latest published baseline
under the existing settings-transition lock; do not reload the potentially
invalid disk file or replay a setting specific to the old chat. No new
method, permission or process identity change.

Apply the witness and then the source patch after the checked owner drain.
The native integration test observed the wrong boot marker with the
previous compiled CLI and the published marker with the new actual CLI,
same PID and a new session; the old chat's temporary mode did not carry.
All seven tests in the native rotation group passed. The exact Core
composition includes the companion CLI grace patch. No graphics/Portable
or claim of restart durability.
