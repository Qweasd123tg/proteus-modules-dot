# Native ACP and model targets on the verified Core composition

The same pinned 21-patch staged Core tree and actual ordinary CLI binary
from the CLI follow-up were used for these full integration targets.
ACP server: 11/11, local stdio. Model process: 18/18, synthetic local
workers. Includes separate response/cancel/timeout paths, provider error
typing, slow-consumer backpressure and cancellation after dropping an
unpolled or polled model stream. These are separate test targets, not more
tests counted from the CLI or process-pool results.

This is not a live provider, native Desktop or complete Portable test.
Catalogue compatibility across every restart or profile is not claimed.
