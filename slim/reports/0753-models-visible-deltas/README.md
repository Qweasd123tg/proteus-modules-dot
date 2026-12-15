# ARCH161 / Models: shared visible-delta wire primitives

Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `3802130ad0a20b76ac2525aa1e7c18c7aa090ebd`. No remote writes.

Both Pi and OpenCode independently duplicated the exact Unicode non-whitespace test and both model/v1 display event DTOs. `components/model-runtime-js/visible-delta.mjs` now owns the shared predicate and construction of `TextDelta` (explicit `phase: null`) and `ReasoningDelta` (no phase field). The physical stream states are **not** merged: Pi continues dropping redacted reasoning from visible events and owns per-index whitespace/separators; OpenCode still owns SDK block ordering, suppression, corrections and terminal events. No change to cancellation, raw tool/opaque data, profiles, identity, auth or tool permissions.

This is an ownership consolidation: **+20/−6 production JS lines (+14)**; installed source grows 433 bytes for Pi, 421 bytes for OpenCode on each base. No app RAM, responsiveness or allocation claim.

## Two mutually exclusive application variants

| Exact input | Patch | Before → tested tree |
|---|---|---|
| Clean Modules base | [model-visible-deltas.patch](model-visible-deltas.patch), SHA-256 `4c136ee4e53184c95c143219e39ec5a9854f918d024c4e00062312142baff8b5` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` → `688285c002474028fb0fd2bf758dec6b5d9fb46f` |
| [Full 128-patch Modules sequence](full-stack.tsv) | [model-visible-deltas-stack.patch](model-visible-deltas-stack.patch), SHA-256 `9e7e2f506de07662fa1e5507495bf2bcf478da0f11f254298d64147fb15392d4` | `aa1cfce11c0453b6b114e35e9eee0eebdf87fcc8` → `59dbc47efbd43fae11d7e960d3916397956fcc32` |

The complete stack contains the #0749 and #0751 alternatives. The variants place the same logic using the import/whitespace contexts of their respective verified tree. Do not apply both or assume an untested partial stack. Private Git indices checked forward apply with strict whitespace, exact resulting tree, rejection on repeat, and byte-exact reversal to each starting tree. Installed JS bytes checked back against those indices.

## Evidence

- **157 passed on each stock side; 159 passed on each stack side; 0 failures.** Pi 57/59, native OpenCode-model 55, OpenCode workflow/projection 45. Three identical cases skipped per tree because sibling portable Core was unavailable: native model metadata/options/validation and persisted selection, quota database identity/Go windows/USD budget, and overflow acknowledgement plus one tool effect through cold resume.
- [visible-oracle.mjs](visible-oracle.mjs): **295 strict serialized observations per base**, common digest `20d0c210cd0f12ad31a66b1e7874f7b501c8d743fd1eeb2404f6ab6442c0326a`. Pinned provider paths: Pi's real private block state exported only in the test loader; OpenCode's real collector. ASCII/Unicode whitespace versus BOM, zero-widths, interleaving, suppressed projections, shorter correction, trailer, shape and errors.
- [mutate.py](mutate.py): 4/4 intentional regressions detected on each base (JS instead of Unicode whitespace rules, missing Text phase, spurious Reasoning phase and wrong event family). Temporary scratch copies only.
- [pi-wire.py](pi-wire.py): actual installed Pi worker with a guarded in-memory SDK runtime fixture. **18 normalized frames/profile** (9 callbacks): Codex 9,741 bytes `b57137f7cddfc4987b4deb776c9e970d2c6c524491b0fc8b5dcdf7cdc0e2b6ee`, Go 9,753 bytes `94418bc72b5f262f80690d8ad3332570c849d3bf781ee76a2483ba124c3568e4`. All four trees equal for buffered/streamed/resumed answer, signed and redacted reasoning, rare whitespace, intended newline, refusal, and cancel-before-first-callback acknowledgement.
- [opencode-wire.py](opencode-wire.py): installed OpenCode Go/Zen with synthetic providers and in-memory SSE: **49 normalized frames** (30 callbacks), 20,801 bytes `fab8331b44bc9e8acfa2fa86509b98203837b3f9edcb5bbc1217b8baa6ea6d41`, and **10** captured requests, 7,639 bytes `f417f81a58ee7611c5ab1cac00fa6479c3e8b6dcb30de66b5406b6c922a8b3ef`. Both profiles preserved Unicode prefixes, event phase fields, buffered/streamed rendering, tool output on resume, a refuse path, and cancellation before the first callback ACK. Exact by profile on all four trees; only random IDs normalized in wire frames.
- Pi SDK 1.5.2 / Node 24.24.0 and OpenCode SDK 2.0.22 / Node 24.12.0; installers reused identical pinned local dependency trees rather than reaching npm (15,535 and 37,263 files verified by inode per prefix). Sockets disabled in fixtures. No real provider, external account/API, GUI, or full portable Core test claim.
