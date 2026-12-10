# W116 — transfer module manifests into the CLI listing

Exact Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, base tree
`0de6d898279f6699b67db599c2fe49f5099446b2`; prior work checked against Dot
`cbc48ee56ec1755967311081a70dfa2b4da20b9e`.

`modules list` builds a local inventory and never uses it again.
Previously it cloned the full manifests (including version strings,
capability arrays and descriptions) into the temporary sorted rows
before formatting. `ModuleCatalog::into_manifests` now moves the owned
manifests out and drops the unused catalog before rendering. The previous
owned-copy method and the consuming method share the same stable
kind/id comparator. The renderer itself and the catalog construction,
validation, optional exports, and module execution are untouched.

The consuming method is an additive Rust API used by the CLI binary;
existing methods do not change signatures. On the listing route the
catalog is fresh and contains no connected worker instances.

Patch SHA-256
`f29523147c708a65fb84e4474a6fc3a3e9be42287e29f1758e4c14d1aee37b2f`,
candidate tree `878929c7d7f509a3170d8046a1b32d16b8fbe184`.
Forward and inverse checked on a fresh temporary Git index. Compatible
in both application orders with Dot #0422 (combined exact tree
`b4dabd16efc0620b6cb64dee9906c55f24445146`, source-only).

## Native CLI verification and allocation witness

Rust 1.95.0 `cargo +1.95.0 test --frozen -j2 -p proteus-core --test cli_dispatch
--no-run --message-format=json`, actual `proteus` binary and integration ELF
both freshly built from this isolated source (verified per artifact).
CLI SHA-256:
`53a6231f4326b03dc8ac93e2c373ae9290f429a79e2f43fe179f9e865db0b756`.
Integration ELF SHA-256:
`98063a06dbf566307122961d2b4af656bc630e2b86f020f5262a776deacf0461`.
**2/2 native**. The targeted integration check verifies both exact
manifest value/order equality with the prior path and identity of original
id/capability/description allocations after the move. It also runs the
actual listing route on an isolated local config containing a deliberately
nonexistent component command, a duplicated id across separate slots and
Unicode metadata. Table rows/ranking matched and no component ran or
created data. The other test exercises unchanged CLI parser errors.
Logs `FINAL.tests.log` and `FINAL.adjacent.log`.

`measure.rs` links the exact library and counts the manifest
projection operations after building a synthetic catalog. Old uses the
unchanged copying traversal; new consumes it. The expected owned manifests
are outside the measurement, and full values match. The allocator window
includes sorting, but not config parsing, renderer, stdout, startup or PSS:

| Entries | Alloc/realloc | Requested bytes | Extra live peak bytes |
|---:|---:|---:|---:|
| 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| 1 | 10 → 1 | 793 → 512 | 793 → 149 |
| 100 | 902 → 2 | 53,667 → 25,600 | 53,667 → 12,442 |
| 1,000 | 9,002 → 2 | 536,667 → 256,000 | 536,667 → 127,644 |

The allocator peak is incremental above the already built catalog and
reference values; freeing the catalog contributes to the consuming path's
lower peak. No timings or system-memory benefit is claimed.

[Замер аллокаций](../diagnostics/wave116-core-manifests/measure.rs).
