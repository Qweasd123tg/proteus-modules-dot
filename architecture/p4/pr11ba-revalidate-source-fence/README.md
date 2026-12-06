# P4 / PR11ba: Reverify a prepared pair under the real old-writer lock

The prepared bundle is still **not** a decision to switch writers. The
Modules patch accepts a cold receipt with an independent digest, verifies
the exact old origin and both role seals under the existing reacquired
fence, compares projection and all captured auxiliary files with the current
donor, and returns a borrowed proof that cannot outlive the lock. No new
marker, external interface or writer is enabled. The verifier reuses the
existing audit visitor and does not collect all records.

Three native Modules tests passed, each exercising real stock JSONL and
SQLite. Reopening an unchanged donor works; a legitimate second metadata
CAS with the same stored JSON and untouched journal invalidates the stale
prepared bundle because its auxiliary operation receipt differs. A normal
stock reader still sees that new metadata. The original ordered-history test
is included as a control.

Six independent real binary libtest processes also exercised the ordinary
CLI parser, actual nested profile loader and permission resolution against
the synthetic original tab address captured in AZ (normal, plan, normal
for each stock backend). They do not execute the production command or
start a backend/model/writer.

Apply the [Core patch](patches/01-core-cli-profile-observation.patch) after AZ
Core `c94ee724dc9e46e25df637d2fc9eb4cc0f0a1e09`; build the default-feature
`proteus` binary libtest via `cargo test --locked -p proteus-core --bin proteus --no-run`.
Use [the controller](checks/check-cli.py) with the exact binary and an
independently pinned, private result from rerunning the AZ synthetic
controller. Apply the [Modules patch](patches/02-modules-recheck-under-source-fence.patch)
after AZ Modules `064105ef1df4ff81b18aff6b0871047e3b7b59f6`; build the exact
`session-storage` libtest with the existing AV/AZ dependency overlay.
[The Modules receipt](checks/native-modules.json) lists exact native test
names; [the CLI receipt](checks/native-cli.json) records its separate scope.
See [the remaining cutover decision](next-cutover.md).
