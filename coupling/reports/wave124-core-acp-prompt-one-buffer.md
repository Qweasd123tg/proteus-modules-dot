# W124 · Core: format ACP multipart prompts in one owned buffer

Source: Proteus-core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`. Reviewed against Dot architecture/reduce-coupling `aa937410baa7f486f84827ba2f66cc765c5c70ed`. Independent of the old single-text fast path, which is retained.

Editor-supplied text blocks and resource-link labels are normalized into one canonical prompt. The fallback previously materialized a vector of per-block strings (including a fresh formatted string for every link), joined them, then dropped the inputs. The patch validates and sizes borrowed blocks, reserves exactly the output length, then appends while consuming the blocks. No resource is fetched; URI text is copied as given. The single tight text block still moves without copying. Unsupported block and empty-input errors, whitespace checks, order, Unicode, separators, and narrow retained capacity are unchanged. Unrelated session configuration and permission handling are untouched.

## Checks
- Frozen Cargo 1.95.0, `cargo +1.95.0 test --frozen -j2 -p proteus-core --lib --no-run`, and resulting native test executable `app_server::acp:: --test-threads=1`: 9/9 passed, 854 unrelated filtered. Test executable SHA-256 `4ce0ffa85adea0e9867e9758797fd64bf7c61df140d46b86c0fb7637e9e79971`.
- Isolated native comparison compiled the literal old and new function bodies against the installed real ACP v1 schema and the original invalid-error implementation. 9,331 cases (all 0–5-block sequences over empty/whitespace/Unicode text, two resource-link variants, unsupported image); full output or debug-serialized error identical. Oversized 1 MiB-capacity singleton shrinks to 2 bytes in both.
- Clean application on the pinned source followed by file byte comparison; rustfmt check passed.
- Synthetic allocation witness (input objects created outside counting, current thread only, including reallocations):

| Fixture | Output bytes | Requests before → after | Requested bytes before → after |
| --- | ---: | ---: | ---: |
| One resource link | 29 | 5 → 1 | 123 → 29 |
| 256 text + 256 links | 9,983 | 770 → 1 | 40,191 → 9,983 |
| 512 text blocks | 4,607 | 2 → 1 | 16,895 → 4,607 |

These are allocations while normalizing in-memory input, not whole-process PSS or application startup. No GUI, external provider, network, or full workspace test invoked. Production patch SHA-256: `2c55081eafc0ce4d2d41157d24f4db0cb214174bf1f135f7b9ae21ad229990a0`.
