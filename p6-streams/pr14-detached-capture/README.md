# P6 / PR14: detached captures require the exact owner and generation

Test-only for existing Modules CaptureStore. Create two stores with the same numeric local handle index and feed four synthetic bytes directly to the normal writer. A distinct detached ExecutionId and an old generation are rejected, while an exact current owner gets a bounded two-byte range. No subprocess, CLI command, permission flag, fake chat or session. Stale handle is not a capability.

**4/4** native tests: this witness, bounded sequential ranges, sealed results after their execution lifetime, and an active reader lease surviving map expiry. The actual shell-tool library compiled on the pinned source and reused exact dependency artifacts from earlier coordinated Modules build; [inputs](inputs.json) and [native log](native-results.log). No shell processes were invoked. This is ephemeral output retention; handle does not make a durable artifact after worker restart or beyond the configured lifetime.
