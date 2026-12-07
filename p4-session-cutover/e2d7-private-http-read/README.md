# P4 / E2d7: Open the migrated session on the existing read-only local API

Private anchored startup retains the original profile, alias and UUID.
It validates and binds the protected loopback listener before the
worker runs, then consumes the verified first append through the
existing immutable saved-read state. A different session or an
ordinary startup is never a fallback. The ordinary CLI and default
Desktop launch do not select this private startup.

Apply Core 0001–0003 on the exact E2d6 production launcher tree
`e1645cbd6335bbb03ff63d7b0e414ae091339647`, yielding
`3e5887ffa4a8fe30df3824a7146521781df46df1`. The native test needs
the prior E2d6 Core witness plus 0004, yielding
`c289790975499770a3f94b7d75d028d3c97ff90c`. Keep the same
exact Modules worker and fixture cases from the E2d6 packages.
The controller instructions and exact hashes accompany the receipt.

This narrowly proves read-only API startup for a small supported
synthetic session. It is not a product or Desktop switch, live writable
continuation or a long-history benchmark. The existing private 4 MiB
reply bound concerns serialized bytes, not message count. Large
histories and incomplete ownership transitions need separate gates.

The exact native Core test executable reached the existing protected
API through the exact non-test Modules worker. On each of JSONL and
SQLite, two passes over five existing read routes matched the
independent expected four-message history, source alias and UUID.
The no-token read was rejected and the sibling did not appear on
the anchored route. Durable bytes and file identities were unchanged;
only an existing lock PID was updated per backend. Three focused
prior Core checks passed. The source route still omits send; the
HTTP controller did not attempt a send.
