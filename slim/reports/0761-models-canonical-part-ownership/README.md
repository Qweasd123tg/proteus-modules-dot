# ARCH162 / Models: part ownership belongs to its scope

Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `af6b6c9b5232430dd5ae8db1f58c8addc67c7fe3`. The prior 131-patch Modules proof was published at `524e4d5ecbc7ac9e21d08c8401d84264726e117f`; the selected paths from the actual working Dot pin reproduced every tree. No remote writes.

The standard canonical-message constructor and OpenCode compaction, instruction hook, and sampling workflow each manually assembled a canonical part. `components/module-runtime-js/canonical.mjs` now constructs the common envelope once, with distinct constructors: **`requestContextPart` always produces `context_builder/request`; `conversationPart` always produces `conversation` with caller-provided provenance.** It has no default scope that could accidentally promote a request-only part to history. The caller still chooses IDs and payloads. Stable context/instruction hashes, bound IDs for conversation records, validation ordering/multi-part conversion, synthetic-instruction deduplication, and phase separation stay put. No new cross-workflow dependency, no storage, router, provider, execution/approval or permission change. Only the instruction hook gains an import from the existing DTO owner.

Production **+18/−11 JS lines (+7)**, +336 installed JS bytes on both bases. This patch removes duplicate ownership of the four part fields, not all literals in unrelated modules. No speed/RAM claim.

## Choose only one patch

| Verified input | Artifact | Before → after tree |
|---|---|---|
| Clean Modules | [canonical-part-ownership.patch](canonical-part-ownership.patch), SHA-256 `f8ce13d95a261405c6db8dddf2605b467944b0323c2483081766770b1bba90ad` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` → `427a662d95c5c1c8923a7ac9448d1c88557dfe3c` |
| [Full tested Modules stack: 131 predecessors](full-stack.tsv) | [canonical-part-ownership-stack.patch](canonical-part-ownership-stack.patch), SHA-256 `5f71a911d7cd93c92dd3cecea89f681136863701e3e921a38b86300262065d1b` | `ca68f6cc7fcb3c3ec264923aa9779a34b576e4f3` → `f8549f766c8e10c4d8a87da9e12e17c2aed10fb6` |

The full stack uses the #0753 alternative and older layout changes affecting ID/import contexts. No arbitrary mixed predecessor set is claimed. Private indices matched forward apply with strict whitespace, rejected repeat application, checked exactly the tested tree, and reversed to the exact starting tree.

## Evidence

- **157 passing tests on each stock side and 159 on each full-stack side**, zero failures. Pi source suites 57/59 (shared canonical helper), OpenCode model/worker 55, workflow/projection 45. All four trees had the same three unavailable portable-Core skips: model metadata/options/validation with persisted selection; Go quota identity/windows/USD budget; overflow acknowledgement and preserving one tool effect through cold resume.
- [part-oracle.mjs](part-oracle.mjs): **328 A/B observations per base**, common SHA-256 `8ce9e6bf274cac2c0a11bfc1bee8118e40dc86f52f964bd97db3853389d3d924`. Real canonical binding, request projection, instruction dedup and compaction converters; exact stable IDs and part ordering/shape, unchanged input and payload references, preserved conversation versus request scopes, and malformed late-block refusal.
- [mutate.py](mutate.py): 4/4 intentional defects caught on each base: wrong request scope/provenance, wrong conversation scope, lost caller-chosen part ID. Temporary source copies only.
- [part-wire.py](part-wire.py): installed OpenCode workflow and prompt hooks with a fake local Core host, two selectors, prompt projection idempotence and exact stable UUIDv5 values. Zero, one, and three context-chunk scenarios; the model sees request-only chunks, checkpoints preserve only the actual conversation output. Two deterministic cancellations before stream-start ACK never checkpointed. All **93 normalized frames** (52,757 bytes, SHA-256 `960d4f30931a29a0ada144c3b4de4d22270049708b50f960c56b2ef672e2326d`) equal on all four trees.
- [compact-wire.py](compact-wire.py): installed compaction and model worker on offline Go/Zen fixtures with same-scope PNG read, real pinned compaction parser and local callbacks. Multi-part assistant prompt conversion retains ordered conversation parts, distinct IDs, and runtime provenance. Unknown role and invalid attachment rejected; two cancellation cases. All four trees: **33 normalized frames**, 51,657 bytes `a7d5105871e9a102116f1977fa79526f1cd6967f1ab7980bef23c9263a1e88a9`; **4** fake requests, 5,590 bytes `4a3f49a7538dfe50b4d0250e68baa3345ccfca931797a141a5d4c25de964d79c`.
- Installed OpenCode JS checked byte-for-byte against the exact Git indices. Node 24.12.0/pinned SDK 2.0.22; existing identical-lock dependencies reused offline (37,263 files verified per prefix). The PNG and prompts are synthetic. No live credentials/API, actual Core/GUI, or performance measurement.
