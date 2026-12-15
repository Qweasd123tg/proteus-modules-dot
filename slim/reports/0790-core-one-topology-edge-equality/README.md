# ARCH167 Core: one equality rule for topology edges

Reuse the existing wire DTO's derived equality for deduplicating consecutive
edges rather than listing all of its fields again in the topology builder.
The sort still uses only `(from, to, kind)`, is stable, and leaves unlike
labels in their insertion order for an equal key. Dedup remains adjacent:
`enabled, registered, enabled` is three distinct consecutive observations,
not two labels, while consecutive copies of the same full edge are removed.
No generation of edges, graph API, DTO fields, permissions, tool access or
wire format changes. One product file, +3/-10; no new tests added to Core.

## Application

- Core stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d`. Tree
  `7e4105b1da86c30c3c30a412655f1aa1198f7faf` →
  `13fd52a8ecbf932d110e890429fd627fd1b0889e`.
- Dot `888c3427ec06bbf84d8e0f2bec3177dfa4fe741e`, compatible 62-change series
  through #0786. Tree `92cf7919ea8f8782004c5a10e4f3248cb4a72cd9` →
  `6243be9de02d7628ffa7a41e3f90546bde9fe2a7`.
- `verify.py` checks 27 clean/full/intermediate/optional stack orders,
  exact forward and reverse including the optional hook/profile/catalog
  fixes, and five native input file contents and modes per variant.
  The series does not include #0631. All changes use an alternate index.

## Native proof

Rust 1.100.1; checked by `rustfmt`. The seam compiles the exact production
edge projector, graph renderer and renderer helpers, the complete published
topology DTO source with its Serde derives, and the actual tool source
contracts. Dependencies are the cached Serde and JSON pair picked by the
original contracts build fingerprint, read-only. No new Cargo build.

Each of the four exact source variants passed 4 existing unit tests in two
run orders. The independent edge oracle groups by order key and tracks
consecutive labels separately. Across 4,095 topology fixtures
(1,023 exhaustive short label bit patterns and 3,072 varied layouts), every
one of 141,702 edge rows and 41,595 mixed-label adjacent pairs matched.
JSON DTO serialization/parse round-trip and the actual Mermaid renderer
matched in every case. Shared framed JSON+Mermaid SHA-256:
`2b7a94e0fe1d4c2ab5fe3d9cc590a27db0acf9c6d2bdf5dac7f09bb5c19f72bd`.
The test rejected both a dedup mutation ignoring labels and a sort
mutation making label a fourth key.

Reproduce in the pinned workspace with `python3 -B verify.py`, then
`./run.sh stock stack-stock chosen stack-chosen` and
`./run.sh stack-chosen chosen stack-stock stock negative-labels negative-order`.
This proves the isolated projector-to-wire/graph seam with fixture
topologies, not full app assembly, CLI/API server, GUI or provider. No
latency, allocation or PSS claim. No remote writes; temporary native
binaries removed.
