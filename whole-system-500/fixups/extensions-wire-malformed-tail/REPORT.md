# Extension IPC test harness: do not accept a malformed trailing frame

Test-only supplement; no change to the product SDK, frame encoder, protocol, or launched extension capabilities. The ACK test peer and wire runner now use one ordered reader: valid object frames, a parsing error if present, then EOF.

Previously a valid expected prefix followed by malformed output could leave the wire test green after the child exited successfully. The shared reader preserves the prefix, rejects invalid UTF-8, invalid JSON and non-object frames, and reports the parsing cause during wait or close. Wait reports that cause once; close still evaluates existing process exit and stderr checks first.

Validation: on Python 3.12.16 and 3.13.5 each, five existing tests passed before and after, and the three new tests passed after. These run inert Python children and isolated preferences; no native extension, Cargo or network service was run. A separate synthetic seven-tail comparison used the production test-reader source, including trailing malformed text followed by valid JSON; the normal 111-byte valid trace had the same SHA-256 54510da071368e9c905119ba15ba3c9812da7e90c349c284044607980cd99a16.

Base Extensions 80417ab0cb8dd26dbea1f21d3622b93769138e01. The patch follows #0248 in the numbered series. Exact Git apply and reverse passed in the full scoped Extensions chain on both bases (20 numbered changes plus this supplement; 485 entries). Final clean tree 64e792dfe8807d8a91ffe7b381465f8d0d31273e and stacked tree c54b2be0e0575815479bef9313ea61c6f30ea0bc. It is not included in the numbered series. Do not chain the separate inventory-report supplement onto this one: that older alternative uses a pre-#0248 version of the summary code.
