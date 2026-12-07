# Native Core CLI follow-up

The exact 21-patch staged Core source composition in inputs.json built a
fresh ordinary CLI plus the two named test targets. In one run all 53 CLI
binary tests and all 26 process-agent pool tests passed. The input digest
list is the 18-patch Core cohort plus the three stdio follow-up files.
The locally pinned binaries are identified by SHA in the receipts below;
the rectangle is the separate example built by Cargo with the published lock.

The new executable was also used in the usual local Core registration
and /send path for the locked external Rust example: absent before explicit
activation, one call after it, result persisted after a cold read. The
tests use normal synthetic profiles and local processes, not live models,
Desktop installation or any Portable archive. The exact reference/storage
fixture pins are not a claim of a release set.
