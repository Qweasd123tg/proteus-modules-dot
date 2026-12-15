# ARCH165 / Models: one installed OpenCode reply pass

**Artifact:** [opencode-broker-one-reply-pass.patch](opencode-broker-one-reply-pass.patch), SHA-256 `c8cb92b52a45185fc5f7ad95ab85759affea66766c4eca2af8ce52342ccf460d`. Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `bcb32f377e7c9db8f42631c51a78bfda44e31210`. No remote writes.

The installed OpenCode workflow processed every reply part to build native SDK events, then traversed the same decoded parts again to assemble visible text. The JSON-line broker now collects visible fragments during the event pass and still joins them **after** checkpoint acknowledgement. It receives fresh JSON for host callbacks, so the later acknowledgement cannot mutate that reply in place. In-process callers may have a callback that edits the same reply object during checkpointing; they retain the late `replyText` pass. This is a removal of the duplicate **installed** pass, not a change to any in-process contract or a merge with Pi.

Only `workflow/opencode-runtime/workflow.mjs` changes. Text fields/newlines, empty parts, reasoning exclusion, returned history versus final text after a replacement ACK, failure/cancel ordering, providers, and tool/permission steps stay unchanged. Production +15/−8 JS lines (+7), +507 installed source bytes on both bases. The fragment array lives through checkpointing on the broker path; no overall memory or latency benefit is asserted.

## Exact proof (one patch for both)

| Input | Before | After | Reverse |
|---|---|---|---|
| Stock Modules | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `2ffa6bd9c79a54e18d080c01182279c678577bb6` | exact stock |
| [Entire 140-patch Modules order](full-stack.tsv) | `3c609a17d67e48b415d9fe4ab31a4d315b4fbeeb` | `598947410e216a4292f41f785390cb947f2d9f6f` | exact stack |

The prior sequence includes #0770 alternative and all earlier proven patch alternatives. Private Git indices verified strict forward apply of the **same file**, rejects repeat, exact tested tree, and exact reverse.

## Verification

- **100 tests pass on each of the four trees**, 55 native model/worker and 45 workflow/projection; no failures. The three common skips remain: sibling portable Core unavailable for metadata/options/selection, quota identity/budget, and native overflow check/one tool effect across cold resume.
- [broker-wire.py](broker-wire.py): actual installed JSON-line worker, Go/Zen fixture selectors, fake local Core, ordinary/canceled requests and an ACK returning a distinct history. All four returned exactly **93 normalized frames** (330,681 bytes, SHA-256 `cd240979171541c1d986a823f7f2538890b884b0058a4737870c695538b7c658`). Test-only preload counted six event passes, reply part sizes `[4,35,1026,4,35,1026]` per tree. **The second pass was called 6→0 times, avoiding 2,130 part visits across the six successful synthetic replies**. Two cancels before response still did not checkpoint. Count only, not a timed or memory profile.
- [direct-oracle.mjs](direct-oracle.mjs): **56 exact comparisons per base** after preserving mutable in-process checkpoint semantics, SHA-256 `5619923f6d12ffbd05a8f01eca4b40ea8c6786f64d06b5b85658e9ec654a3f6d`. A callback editing, replacing or removing parts still affects direct-call final text as before. Distinct stored-representation ACK, failure and early cancellation also covered.
- [mutate.py](mutate.py) catches three independent mistakes on both bases: prematurely snapshotting in-process replies, failing to eliminate the installed pass, and including the separate reasoning field in final output. Isolated fixture copies only.
- [compact-wire.py](compact-wire.py): installed companion model/compaction smoke unchanged, **39 normalized frames** (53,398 bytes, SHA-256 `2ca0dccaf2ac89f9e919f6e9f9d00d2f692eb3e619daa2fa07adb2b6def0e1f1`) and six in-memory requests, exact on all four trees.
- Installed JS checked byte-for-byte against tested Git indices. Node 24.12.0/pinned OpenCode SDK 2.0.22; same-lock dependency tree reused offline, 37,263 files verified by inode per prefix. No external inference, account/API, GUI, or real full Core run.
