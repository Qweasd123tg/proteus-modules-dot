# Pi workflow: don't re-copy the already canonical SDK transcript

The installed Pi loop has two histories by design. The native `runAgentLoop`
owns its internal transcript and declares system/tool state there; Proteus's
`streamFn` sends the current Core history, with profile instructions and
checkpoint rules intact. The Pi 1.5.2 `convertToLlm` callback was nevertheless
doing a full `map` followed by `filter` for every sampling iteration. Its
ordinary `system/user/assistant/toolResult` branches return the same row
objects. The pristine archive used a private copy with one `push` per row
instead. The patch returns the SDK's existing vector when all rows are already
ordinary, without exposing it outside that SDK boundary or mutating it.

The pinned SDK still owns branch/compaction summaries, custom messages, Bash
history, unknown-role filtering, system/tool declarations and normalization.
An uncommon row (including one backed by a legacy native header) or a
non-plain array falls back to the original full converter. No changes to
model/tools selection, request options, model adapter, compaction hook,
provider binding, stream/cancellation/checkpoint ordering or permissions.

Use the ready patch on stock Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3`
or on the exact f5ac48a1 archive stack of 160 selected Modules patches through
Dot `d2ad52d0ded47fd7febc69d6c4b1bbc91fb9b92e` (#0826). Use the mutually
exclusive pristine alternative only on pristine
`f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`, not together with historical #0640
or the ready patch. `full-stack.tsv` records each archive intermediate Git tree.

| Target | Exact base Git tree | Patched Git tree | Native tests per side |
| --- | --- | --- | ---: |
| Latest ab511712 | `11d6db9db6fc6f40210194acf25e5764391cb2c5` | `bb350d9fadb4c41fbbb0d185fd0854af9a6ec3ba` | 59 |
| Archive through #0826 | `5ec443b79ed70ed7d49ef7a025b305ad6c99fa85` | `0ec0cb098d3223ff002961fe2e92a09f9f2c5b34` | 59 |
| Pristine f5ac48a1 | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `e5a7e21b1753315a7219df1230c52fda7a1f5447` | 57 |

Forward apply, rejection of a second apply, reverse, and all unique tree
identities checked with no fuzz or 3-way. Product changes one file: +14/−1
lines and +599 installed JS bytes on latest/stack (the compatibility guard);
+7/−15 lines and −128 installed bytes on pristine. No test or lockfile changes
inside the patch. Installed worker code matched the index byte-for-byte, with
15,535 inode-equal files in the read-only exact-lock Pi dependency tree for
each install. Node 24.24.0, Pi 1.5.2.

## Installed worker evidence

For each pair, the normal workflow ran with the actual pinned Pi SDK on both
synthetic Codex and OpenCode Go profiles, with local mock Core callbacks, one
real benign local-file read in each worker, and no external API, credentials,
or network. **488 identical normalized JSON-RPC frames (3,468,900 bytes)**.
Runtime covered a 1,024-record prefix, two-step tool turns, accepted vs
uncommitted checkpoint ACK, cancellation while a model callback is pending,
and six legacy/native-role cases including an excluded Bash row. Initialization,
context, and a non-triggered compaction hook were also checked.

The witness instruments the **actual** SDK convert callback with an observation
only. Its 46 native message-vector signatures per pair match exactly, with 22
ordinary input vectors passed through by identity rather than copied and 24
fallback vectors converted as before. The 22 ordinary vectors contain 4,270
rows. This removes 44 `map/filter` array instances and 8,540 duplicated row
references on current/stack (22 arrays and 4,270 references on pristine),
calculated from the observed calls and actual converter source. No app RSS,
latency or throughput claim. Normalization is limited to generated UUIDs and
fixture path in wire frames, and fixture path/measurement clocks in the SDK
witness. Actual roles, model/options, tool declarations, order, public fields,
and errors were compared, not normalized away.

`sdk-converter-oracle.mjs` compared 2,055 direct conversion inputs per pair:
1,025 normal plus 1,030 fallback inputs including three equivalent expected
refusals; exact supported/unsupported roles, sparse arrays, subclasses and
identity. Worker witness caught all three mutations (restore redundant
converter, skip legacy fallback, lose leading system). No full Core,
Desktop/GUI, live model or full Portable build.
