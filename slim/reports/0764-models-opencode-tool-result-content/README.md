# ARCH163 / Models: one OpenCode tool-output content projection

Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `428e15c875889daa53130ecc1b0e626f0f6e3c3e`. No remote writes.

The OpenCode model adapter and durable compaction independently built the content of tool results: leading plain-text output, ordered attachments, text blocks and inline file DTOs. `components/model-runtime-js/opencode/tool-result-content.mjs` now owns conversion of that content. The two entry points preserve their **different** contracts: model history keeps canonical JSON as text and its existing image conversion; compaction keeps only text and inline images, with the original MIME/data checks and diagnostics. Model iteration still visits holes like the original iterator, compaction still uses the original `.forEach` semantics, and invalid noniterable/array-like errors remain exact. Error envelopes, tool name/binding, permissions, dispatch, role, provider/session identity and cancellation are still caller-owned; reverse compaction conversion did not change.

Production stock **+33/−25 JS lines (+8)** and +597 installed JS bytes; full stack **+31/−25 lines (+6)** and +478 installed bytes, since #0712 already owns inline file DTOs there. This is an ownership consolidation, not a resource/latency claim.

## Exact application and reversal (choose one)

| Verified input | Artifact | Before → tested tree |
|---|---|---|
| Clean Modules | [opencode-tool-result-content.patch](opencode-tool-result-content.patch), SHA-256 `31bf5943ed469f5798cb355a0e99e7cffa47a61f578ec48d6db5fb91a34741be` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` → `3cdce807dd35cdaae41123e8321a49cdf644987d` |
| [Full proved 134-patch Modules stack](full-stack.tsv) | [opencode-tool-result-content-stack.patch](opencode-tool-result-content-stack.patch), SHA-256 `68cddd0464d317db3b6d2be1e46c754524a0d64b4a2446987acf2352c98be20c` | `149348b96f4d045c04383640ab2ffc22c90946bb` → `09978545c88dd6914c7a08a9a7dcbd27305ec78c` |

Private Git indices proved strict forward application, rejects repeat, and exact reverse. These are mutually exclusive. The full sequence includes #0758/#0761 alternatives, #0621 that moved durable projection into `context-projection.mjs`, and #0712 reused for inline DTO construction. Arbitrary partial stacks are not inferred.

## Evidence

- **100 passes and 3 identical skips per tree, zero failures**: 55 model/worker and 45 workflow/projection tests before/after stock and full stack. Skips require missing sibling portable Core: metadata/options/validation and persisted selection, Go quota identity/windows/USD budget, overflow acknowledgement with one tool effect through cold resume.
- [tool-content-oracle.mjs](tool-content-oracle.mjs): **2,293 exact A/B observations per base**, SHA-256 `cdd980911f39bb382f887c7ecf79f19c6aa7bbb8c24b83be2f61bed4ea38f6a7`. Real model-result converter (test export only) and native compaction-context converter. Mixed order, text/JSON/images, wrong MIME/data, null/undefined, failure fallback, sparse/custom iterator and getter/error order, cyclic/BigInt JSON errors. One intermediate refactor changed malformed-input V8 error text; final patch restores the original expressions and all comparisons match.
- [mutate.py](mutate.py): **5/5** synthetic data-contract drifts caught on each base: omitted leading output, collapsed JSON boundary, altered MIME validation, altered sparse behavior, wrong model refusal.
- [compact-wire.py](compact-wire.py): installed Go/Zen and compaction paths with local in-memory SSE, synthetic PNG/JSON fixtures and fake Core callbacks. **39 normalized frames**, 53,398 bytes `2ca0dccaf2ac89f9e919f6e9f9d00d2f692eb3e619daa2fa07adb2b6def0e1f1`, **6** captured mock requests, 8,345 bytes `3c24a5ada49bffda7b30bbee4dc892bc203073ed19579e4beddb12f8c6d95cd2`. All four trees exact; ordinary sampling accepts mixed JSON/images, compaction refuses the same JSON before issuing a callback; failed tool payload and ordered inline media retain original representations. Two compaction cancellation cases unchanged.
- [part-wire.py](part-wire.py): installed workflow/prompt scope regression retained **93 normalized frames**, 52,757 bytes `960d4f30931a29a0ada144c3b4de4d22270049708b50f960c56b2ef672e2326d`. Matched request-only context/history boundary and two workflow cancels.
- Installed Node 24.12.0/OpenCode 2.0.22; pinned offline identical-lock dependencies reused (37,263 files verified by inode/prefix), installed JS bytes matched Git indices. No live model/account/API or external network, no actual Core/GUI or release performance proof.
