# ARCH193 Core #0940 — one topology entry and edge owner

Exact Core `438d692256c7ba7816752ce707d71127a6ceed73`; exact Dot
`152c0b1860bd131ea808373054ee7f126eb3f45c` through #0934.
`candidate.patch`, SHA-256
`606a3deb9c713e5695acb027ccd54ab904e81253e615f81bb9185ab56fd1a309`.

## Removed

The live diagnostic's one-caller `build_owned_topology_snapshot` simply
introduced `Cow::Owned` and forwarded all arguments to the actual assembler.
Both entries now use that assembler directly. The public
`build_topology_snapshot(TopologyBuildInput)` remains unchanged with
`Cow::Borrowed`. The live caller still collects its owned items from the
same immutable runtime generation and the assembler still moves owned names,
descriptions and schemas. It does not route live items through the borrowed
projection or introduce another generic assembler.

Ordered-hook edges were the only edge class assembled outside the graph's
edge owner. They now use the same edge writer, **after** the unchanged
stably sorted and deduplicated ordinary edge prefix. Their configured order,
numeric labels, repeated hook IDs and missing diagnostic nodes are retained.
No public ABI, DTO schema, topology ownership, permissions, state-lock or
provider choice changes. **+24/−33 overall (−9); +22/−31 excluding the two
test call-site adaptations**. No application-wide speed or RAM claim.

## Git and archive

20 exact strict forward/reverse tree pairs. Both insertion orders where
independent, ordinary append/reverse for the archived series: #0790 changed
the old edge-sort and deduplication hunk and precedes this patch. This is an
ordering constraint in the historical series, not a new runtime dependency.
The existing compatible #0934-after-#0928 patch is pinned as the same prior
change; #0631 is excluded as before. No experimental alternate needed here.

| Input | Before | After |
|---|---|---|
| historical stock +#0790 | `13fd52a8ecbf932d110e890429fd627fd1b0889e` | `894aaefea03eaa5ab0697c24817098e23093057b` |
| current stock | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `15bafc199e9404f39f8deb70e01c2fc0d044a5ec` |
| historical +88 | `9c5329858905a51a0f082dc0562bf8b3c33dbb65` | `f1c0ee823ef04b14a8f3375ec9e8d4d4f41aea60` |
| current +24 pending | `2f08e742120042dcb18b4839bb4b60b902c654a1` | `a48bf3de36240749fb89383f4c8e57b437ed199c` |

`equal-untouched-program.tsv` pins state capture, public input path, shared
model/tool/module projection and ordinary edge ordering. The fixture
manifest pins the actual graph modules, assembly DTO/getters, Core slot
metadata, tool-source classification and exact owned-live reader.

## Native proof

Rust 1.100.1. Full real graph modules and SDK DTOs; exact live observation
method run against an inert immutable fake registry/runtime shell with the
same read-lock boundary. 13 native tests per run (10 shipped +3 witness), eight variants or 776 paired byte-exact outcomes.
The trace has 194 ordered observations including 192 mixed graph cases,
2,587,859 bytes SHA-256
`af4501f0a2695a5f755a0b50c913f323e42c3dc7cf3eadf3f8dfe9c3bf685446`.
Sources cover borrowed CLI and owned live graphs, None/active/foreign model,
profile generation, duplicate nodes and hooks, numeric labels beyond nine,
absent hooks, extra warnings, and the owned tool's allocation transfer.
Controls reverse the authored hook order or force the owned runtime through
a borrowed projection; both were caught, and only the witness is mutated. No registry process,
full CLI/HTTP, renderer launch, application benchmark or real task ran.

No repository refs, worktrees or remotes written.
