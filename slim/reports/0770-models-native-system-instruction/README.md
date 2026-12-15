# ARCH164 / Models: one native-system instruction rank and shape

Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `d8892bdb8c7c2d5f2502b3d021988eda49c50e74`. No remote writes.

Four native prompt producers independently hardcoded rank **100**. The common canonical DTO component now owns that rank. The Pi sampling loop and the OpenCode prompt hook and compaction callback use one `nativeSystemInstruction(text)` constructor. The Pi compaction callback uses the same rank, while keeping its original `kind, priority, text` key order; the other three keep `kind, text, priority`. This changes neither when and how each native prompt is built nor caller-supplied instructions, role provenance, selector/routing, tool admission, cancellation or any security policy. No dependency from one provider to another.

Production **+14/−7 JS lines (+7)**. Installed JS delta, on both bases: Pi +299 bytes, OpenCode +336 bytes. No latency, RAM or performance claim.

## Exact application and reversal (mutually exclusive)

| Input tree | Artifact / SHA-256 | Tested result |
|---|---|---|
| Stock `ad0bb0adfe25818db4d2ce3a698869889de3d700` | [native-system-instruction.patch](native-system-instruction.patch), `cbea2f375d85ce51b4a5d4bff9b94409a337e9748dc95529d94797e5d055143a` | `cfa35a6a12708cb89306723d80e4cce695153e98` |
| [Full Modules order, 137 predecessors](full-stack.tsv), tree `3f50582fbf084f706e84fd4130742087e7047b9e` | [native-system-instruction-stack.patch](native-system-instruction-stack.patch), `7662bd4361fabf2996086593bcf557116a73fa74c58a155133cfe9bb5ebaa145` | `209a1cd429eea532cf64a2b2bbca0ac10bf9ddcd` |

The full stack includes #0764 alternative, and earlier changes to import/layout anchors, including #0761, #0753 and #0758. Private indices checked `--whitespace=error-all`, exact tested tree, repeat-apply refusal, and exact reverse. Do not apply both or assume untested partial combinations.

## Evidence

- **157 passing tests on both stock sides, 159 on both stacked sides; 0 failures.** Pi 57/59; OpenCode worker/model 55, workflow/projection 45. The three unchanged skips require unavailable sibling portable Core: metadata/options/validation and persisted selection, quota identity/windows/USD budget, and native overflow acknowledgement plus one tool effect through cold resume.
- [instruction-oracle.mjs](instruction-oracle.mjs): **66 A/B observations per base**, SHA-256 `c535049f63b5681baa628acbacee70d36882ea2b4d3921a4dedde876324e7e2d`. Real four pathways with local host fixtures, existing mixed-priority instructions (unchanged order), empty/Unicode overrides and compaction modes, exact wire ordering and numeric rank.
- [mutate.py](mutate.py): **4/4** synthetic regressions caught on both bases (wrong rank, changed kind, wrong standard order, lost legacy Pi compaction order). Only disposable source copies were mutated.
- [pi-workflow-wire.py](pi-workflow-wire.py): installed Pi Codex/Go, **94 normalized frames per profile**. Codex 108,657 bytes `e1134266e092178e09de2036c1152e3c50441dbb53acbe7ccbde1bcd65a850c5`; Go 108,684 bytes `9046333b0e63db1630468be7a12c4f18405fa1fe36d349ac3409e30cfcd49259`. Original priority 11/189 followed by canonical native system rank 100, no reordering; same tool continuation and cancellation, verified on all four trees.
- [pi-compaction-wire.py](pi-compaction-wire.py): installed Pi separate profile/compaction checks, same **194 normalized frames** on all four trees, 2,762,939 bytes `ef7ff940357b34fe577910155733f14e40ede916af48bda84f60666996a3e935`. Native compaction callback retains `kind, priority, text`, rank 100, simulated cancellation and unchanged provider selection.
- [compact-wire.py](compact-wire.py): installed OpenCode Go/Zen canceled/noncanceled callbacks with exact `kind, text, priority` shape, **39 normalized frames**, 53,398 bytes `2ca0dccaf2ac89f9e919f6e9f9d00d2f692eb3e619daa2fa07adb2b6def0e1f1`; **6** fake requests `3c24a5ada49bffda7b30bbee4dc892bc203073ed19579e4beddb12f8c6d95cd2`; [part-wire.py](part-wire.py): prompt/ordinary workflow, appended rank 100 and stable preceding instruction list, **93 normalized frames**, 52,757 bytes `960d4f30931a29a0ada144c3b4de4d22270049708b50f960c56b2ef672e2326d`. Same on all four trees; only random IDs and temporary path roots normalized.
- Both installed copies were compared byte-for-byte with the tested Git indices. Pinned offline Pi 1.5.2/Node 24.24.0 and OpenCode 2.0.22/Node 24.12.0; identical-lock SDKs reused (15,535 / 37,263 files verified by inode per prefix). No live providers, credentials, external API, Core/GUI or stock portable build claim.
