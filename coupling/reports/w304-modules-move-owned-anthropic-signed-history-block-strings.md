# W304: move a historical Anthropic content block into its request body

**One local candidate.** Base: Proteus-harness/Proteus-modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`. `model/model-pack/src/adapters/anthropic/request.rs`, owned historical Reasoning arm only. This runs when a later prompt includes that canonical content block; it is not the common path for a plain-text or other-provider chat.

The request encoder already consumes each canonical message. Its old json! invocation serialized both owned strings into newly allocated provider-JSON strings, then discarded their originals. Construct the same object directly, taking ownership of the text and any opaque signature. Missing/empty signatures still emit an empty string. Shrink spare backing capacity on transfer so that short strings from a formerly large stream cannot pin those unused bytes until HTTP encoding. Strings whose capacity equals length need no shrink allocation. JSON key insertion order unchanged, including under preserve_order. No signature interpretation, filtering, auth, policy, history, cancellation, network, routing, or validation change.

## Verification

- The exact clean source file matches the pinned Git object. `git apply --check --whitespace=error` on clean and reverse on the patched source passed. The candidate was also checked after W285/#1424 + W291/#1441 + W294/#1448; reverse-check passed there. rustfmt --check passed.
- Actual Anthropic request/stream/error subsets plus two local regression tests: **36/36 clean, 36/36 candidate, 36/36 combined**. Linked with cached native dependencies; not full Cargo, no transport/API. The fixtures use synthetic strings, no real provider traffic or user data.
- 27 cases combine three roles, missing/empty/present signatures and Unicode/whitespace/escapes; exact block shape and error from a subsequent unsupported content part agree. 126 additional isolated allocator runs: seven shapes × stream key absent/present × clean/candidate/combined × three repetitions in shuffled order. Byte-for-byte request, ordered blocks and signature fields match the oracle, including the empty case. The stream option in these runs sets the request's stream field, it does not test a live stream.
- The two resulting string capacities equal their actual lengths, even for empty strings supplied with 2 MiB spare backing and one tiny block with 4 MiB spare per field. Existing send and error-path tests remain active in the scoped suite; no real transport trial.

## Measured scope: native requested heap above an already-owned canonical request

| Synthetic case (nonstream body) | Extra peak while making request JSON, before → after | Cumulative bytes requested in that phase | Peak through final JSON byte encoding |
|---|---:|---:|---:|
| One block; 1 MiB text plus 384 KiB signature and prefix | 1,444,638 → 3,337 B | 1,445,472 → 3,672 B | 2,100,210 → 2,100,210 B |
| One 512 KiB block, missing signature | 527,126 → 3,337 B | 527,960 → 3,672 B | 1,051,634 → 1,051,634 B |
| 32 blocks, ~22 KiB text+signature each | 46,762 → 24,225 B | 747,129 → 25,955 B | 1,068,061 → 1,068,061 B |

**Interpretation:** removes definite payload copies at projection, without promising a lower peak for the whole request. The unchanged final serialized bytes dominate peak for the representative large cases. No claim about OS PSS, end-to-end latency, other adapters or whole-app peak.

Local reproducer: `build.py` stages the matching model-pack module/test code with `allocator.rs` and `stand.rs` using W271's cached-dependency linker; `measure.py` runs the three native stand binaries against the matrix. Raw samples in `receipts.json`. Patch SHA-256 `74b2d0f1c014adc6cab8d0b1f97f3d364c0a5fb72093f1946cdea4b0e1e8d632`; receipts SHA-256 `7e5135103aa82d0dd31df2aec049fdf4ac1995ff26c562a96f4ce4063fd16036`.
