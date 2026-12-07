# P4 / E0a: A matched private owner observer over real IPC

A feature-gated unary family allows a matched native storage worker to
observe ownership of a precise, already known stock locator. The trusted
launcher binds configured roots, stock backend, physical profile and
independent effective-profile pin at initialization. The request contains
one opaque locator and admits neither file paths for execution nor a
writer grant. The worker calls the real BD source/receiver verifier.
Ordinary stock v2 and the default authority table are not changed.

On both JSONL and SQLite the actual native worker returned LegacyExact
for the ordinary sibling, CommittedGenesis for the marked conversation,
and refused the same conversation with a different synthetic effective
profile pin. Default stock IPC still opened the sibling. Donor and control
bytes were unchanged. The observer may use existing lock diagnostics;
this is not a claim that every filesystem byte is read-only.

Apply the [Core patch](patches/01-core-private-observation-contract.patch)
after BA Core `3088aee342532c68b946f454056037c1ab98d2f2` and the
[Modules patch](patches/02-modules-native-observer.patch) after BD Modules
`95575bef875f1ab59272ca3f86bff83aefc9786e`. Build the matched worker binary
and the `session-storage` libtest with `private-owner-resolution`, using
the coordinated lock and Core path dependencies pointed to the same exact
patched Core. Use [the controller](checks/check-e0.py) with both exact native
artifact pins. See [native receipt](checks/native-check.json).

This does not select an ordinary Core launch, send a turn, open Desktop, or
prove a real loaded AppConfig profile binding. The test fixture pins a
synthetic effective hash separately. A known locator is a precondition:
the next step is the exact saved address before stock Open, which refuses
a marked session; do not treat short directory names as proof against reuse.
