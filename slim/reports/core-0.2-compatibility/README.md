# Proteus 0.2.0 handoff
Snapshot: 2026-12-13 23:39 UTC. Source revisions now agree; this does not certify a release or a full app smoke test.

## Published preview: Desktop `1a049e3a` (00:57 UTC)

[GitHub prerelease v0.2.0](https://github.com/Proteus-harness/Proteus-desktop/releases/tag/v0.2.0) contains the [Linux x86_64 binary](https://github.com/Proteus-harness/Proteus-desktop/releases/download/v0.2.0/Proteus-0.2.0-linux-x86_64.tar.gz), its SHA256SUMS, source provenance and release-smoke.json. GitHub lists binary SHA-256 `ae1eb3d8b75dd2c0dbab9c646b590ab35c40840f737db6aecf2aee52f8e8c64e`. The [exact build job](https://github.com/Proteus-harness/Proteus-desktop/actions/runs/49181937850/job/151304549548) passed 14 relocated synthetic Portable checks; publisher verified the checksums before uploading. The build's asset step additionally requires smoke's recorded source manifest to match the embedded clean tuple and rechecks the archive digest. No native graphical session, live provider, or physical old-journal migration is established by that smoke. Dot patches are not part of the published tagged build.

### What the smoke did and did not recover

- The shipped [standalone aggregate HTTP probe](https://github.com/Proteus-harness/Proteus-desktop/blob/1a049e3a8f449ab8ec85f99806b25c1127e18e33/scripts/smoke_portable.py#L115-L129) completed two distinct executions without a chat, restarted Core, retrieved the original receipt by execution ID and obtained that same receipt using the initial submission ID again. `/sessions` stayed empty. This does not cover detached workflow/subagent completion, pending recovery, or cross-owner isolation.
- The settings transfer smoke checked restored theme and preservation of destination tabs; it did not transfer chat journals. The [0.2 changelog](https://github.com/Proteus-harness/Proteus-desktop/blob/1a049e3a8f449ab8ec85f99806b25c1127e18e33/CHANGELOG.md) states that old physical journals do not open as new Conversation chats. Keep a separate copy of those session directories and the matching older bundle if you rely on those chats; settings export alone is not a chat backup.

## Release source pins

Exact 0.2 pins: Core `67be9d73c1344135ec857bf2859345179a103679`, Modules `62165750859f43c98e03f29c62f084814589ee6b`, Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`, TUI `b7cc2a1bac9ca7bf7f1a21b09c254a72752a9a89`.

[Release-tag workflow](https://github.com/Proteus-harness/Proteus-desktop/actions/runs/49181937850): Core, Modules and Extensions jobs passed. The dedicated TUI gate finished with 220 successful test runs. Modules passed the regression for an ordinary folder with a global Git filter, all 9 compaction and 58 resume tests, including the previously stalled cancellation case. These tests use the upstream pins, not the Dot patch stack. At 00:49 UTC the Desktop job had also passed. [Packaging on the same run](https://github.com/Proteus-harness/Proteus-desktop/actions/runs/49181937850/job/151304549548) verified the clean pinned sources and was still building the archive; relocated smoke, asset upload and publication were not yet verified.

## Follow-up: Desktop `9977b679` (23:53 UTC)

[Desktop main now includes the FreeType fix and an archived v3 vision fixture](https://github.com/Proteus-harness/Proteus-desktop/commit/9977b679a4698a017e2c0a22aefffc0d2ac96d48). **Do not apply the Dot FreeType patch to that revision.** The four dependency pins below did not change. The [follow-up workflow](https://github.com/Proteus-harness/Proteus-desktop/actions/runs/49181252732) was cancelled after the Modules logs showed failures in the Git-context paths. The current follow-up is the separate release-tag workflow above.

## Original 0.2 candidate

Desktop `73c1f9e5d106d4401d995b828214fef754b17dd1` pins these exact revisions in `repositories.json`, and Core pins the same Modules revision:

- Core: `22e7ed2aa9a8775655bc2b5c6651d83357f3e096`
- Modules: `726110b312752240b55dff74cb11c7adea24594e`
- Desktop Extensions: `1b91644625bd3e3ca947abdfcefbb7ac8e49a059`
- TUI: `b7cc2a1bac9ca7bf7f1a21b09c254a72752a9a89` (unchanged)

[Desktop Linux portable CI, exact pinned job](https://github.com/Proteus-harness/Proteus-desktop/actions/runs/49179173246/job/151287697688): the native Modules 0.2 session-storage worker built; `shipped_restricted_profile_runs_search_callbacks_and_persists_a_file_turn` and `new_and_resumed_chats_share_one_owner_and_ignore_retired_preferences` passed. The later TUI Cargo build failed because its job could not find `freetype2.pc` for `freetype-sys`; no complete Portable artifact or GUI pass is certified. These runs used upstream heads, not the Dot patch stack. Desktop now expects extension protocol `1`. Its operations-upgrade script adds `--previous-component-v3` for an old CLI with a new worker, then verifies rollback with the old matched pair; that script is not evidence the run already passed. The history-upgrade vision fixture now asserts component/v1 on both sides: it is not a direct substitute for a fixture that supports an archived v3 baseline.

## Historical mixed-version snapshot (23:29 UTC)

| Pair | Shipped pinned tuple | Current main combination |
| --- | --- | --- |
| Core ↔ process Modules | Core `f39b64d1` with Modules `cf544e60`: wire `v3` and the original slot contract versions | Core `4ea55a2a` expects wire `proteus.component/v1` and slot contract `v1`. Modules main still pins the old SDK. The two cannot handshake. |
| Desktop ↔ extensions | Desktop `784ffa11` with Extensions `90fc2306`: exact extension protocol `4` | Extensions `1b916446` declares and requires `1`. Desktop main still expects `4`; selecting both components from those same unequal heads does not fix it. |

At 23:29 the Desktop pins still selected the old tuple. A release metadata check rejects a single Core swap (first the revision, then the release-version mismatch). An ordinary local Portable build can prefer sibling checkouts or overrides. Tested actual Desktop package guards with synthetic source/build/publish boundaries: 11 of 11 expected cases, seven mismatches blocked before publication; all 13 old bundled manifests accepted and all 13 new manifests rejected by the old host preflight. The old JS OpenCode worker also rejected the new Core handshake in a direct synthetic stdio check before the adapter loaded. Not a full release build or Rust broker test.

## Before switching
1. Keep one known-good pinned bundle. Test from isolated copies of chat data and profiles, including originals of read/write overlays and include files. New Core adds `schema_version=1` when saving a profile; rollback to the old reader requires original profile bytes, not just older binaries. Reading and a save (even a no-op-looking save) are separate cases.
2. Record all resolved source SHAs and installed manifests, not only tags. Hook SDK files `worker.mjs` and `ports.mjs` changed; the old Modules pin matches only three of five files in the new Core. Update the aligned hook SDK and JS workers, not just the Rust dependencies. The current pinned Core/Modules pair matches all five hook SDK hashes. Check external Desktop extensions if any are installed; a protocol change is not a blanket migration for third-party packages.
3. On the aligned tuple, check built-in extensions with the new `hello.protocol=1` and deliberately reject `4`. Keep the prior protocol-4 receipts for the old release. For process workers, distinguish a wrong wire from a wrong slot contract, and check that refusal happens before dispatch.
4. Use three verified test contexts: legacy v3 with physical JSONL/SQLite chats, last v3 with Conversation, and aligned 0.2. Preserve the old fixtures for the old side. Test ordinary Conversation write/reopen/restart and attachments separately from standalone operations. Keep the existing same-wire mixed-generation success/rollback gate; for the incompatible wire split, require an explicit refusal and verify no writes, then reopen with the matching old and new pairs separately. A generic unavailable response alone does not prove protocol rejection or rollback of an earlier commit.

## Patch applicability
- Core 0.2 source-only: seven published changes (#0212, #0215, #0228, #0230, #0232, #0234, #0238) and the separate TUI partial confirmation change applied and reversed exactly. See the apply matrix; no runtime retest of this version.
- Extensions `1b916446` source-only: #0219, #0226, #0231, #0236 and #0237 match all 58 hunks, or 94 including #0214/#0216; reversing restores the source texts. #0219 shares files with upstream but its exact hunks still match. #0231's narrow diff does not overlap, yet the original Plan probe sends protocol 4 and cannot certify protocol 1.

## Independent patch and validation

- [Portable CI FreeType patch](portable-ci-freetype.patch), base Desktop `73c1f9e5d106d4401d995b828214fef754b17dd1`. It adds `libfreetype6-dev` only to the Core job's dependency list because that job later builds/tests the pinned Rust TUI. Five YAML/Bash checks verified that only the Core job's package list changes; Desktop, Modules, Extensions, and the package build list stay identical. Exact apply/reverse checked. Run the release workflow on the patched source without publishing a release to verify the real build. No successful build on the patched source yet. This is a CI fix, not a numbered slimming patch.
- The exact Extensions 1b916446 SDK and that SDK plus #0219 each passed 125 tests with its HTTP feature (5 network tests excluded) and 112 without. Four variants produced identical traces across 48 synthetic scenarios; Desktop's advertised protocol 1 was accepted, while 4, 0, null and the string "1" were rejected. The checks exercised `Host::handle` using rustc 1.95.0, not the full Desktop process or pinned release toolchain. The pinned Extensions CI job separately passed on upstream.
- Both parts of #0240 still apply and reverse exactly on the new Core/Modules sources. They are not upstream and have not been natively rerun on these pins. Ordinary Conversation reopening in CI does not cover every old journal or interrupted-write case. The shipped worker README under `components/session-storage-module` still says v2; the code and storage README specify v1.
