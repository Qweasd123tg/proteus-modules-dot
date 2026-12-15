# OpenCode compaction: finalize the canonical message with its actual parts

The native OpenCode hook validates and projects the SDK's parts before it calls
`host.model.complete`. It used the single-part canonical constructor to get
the envelope and an ID, then threw away its singleton `parts` array in favor
of the already projected vector. Empty/sparse vectors made a temporary Text
part solely for that call. Now both callers use one canonical message assembler,
and the compaction path gives it the final parts once. The normal one-payload
builder still constructs its real part once.

UUID generation is still after all part validation and in the same order,
including the reserved first-part UUID for empty/sparse vectors. The first
ToolResult carries its `tool_call_id`; later ToolResults don't claim that field.
Role mapping, holes, order, `runtime` provenance, conversation scope and native
text/image/tool rules are preserved. No change to Compaction's model/template,
provider ownership, system instructions, tool admission, ACK or cancellation.
No public manifest or wire changes.

| Source | Exact pre-patch tree | Exact post-patch tree |
| --- | --- | --- |
| Latest Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3` | `11d6db9db6fc6f40210194acf25e5764391cb2c5` | `0451659d580f4997fc07db685644d68c91972067` |
| Archive Modules 162 patches through Dot `22e6920c7ee33f94dba38caaf6f8767e8699f61b` | `6c7ec0a90fe16a532aa19d2cf0223ea1c04933d5` | `3d68dba22dd8aada8950a3f868aa8ccfd574735a` |
| Pristine Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `b80b17ea8f770b13edc65fe1a216847aa1902733` |

The ready patch works on the latest and archive rows;
`opencode-compaction-final-parts-pristine.patch` is a mutually exclusive
alternative for pristine only, which doesn't yet have #0761's shared
conversation-part helper. Apply and reverse with no fuzz/3-way; a second
apply is rejected. The archive verifies every tree in `full-stack.tsv`, with
#0829's after-0819 variant and #0831's ready variant. Net product LoC −3
(+13/−16), +19 installed OpenCode JS bytes on latest/archive; +1 (+17/−16)
and +116 installed bytes on pristine. No lock, test or dependency edits in
the patches; source package uses the installed @opencode/core 2.0.22.
Each install's JS bytes match the exact index and immutable locked package
files are linked (37,263 OpenCode and 15,535 Pi verified files).

## Evidence

- Exact private projection oracle: **4,201 A/B cases per source**, including
  2,285 successful native prompts, 1,820 expected native errors and 96 ordinary
  single-part builders with generated/reserved IDs. Includes 586 empty and
  411 sparse vectors, 666 cases with a leading ToolResult and 488 with only a
  later ToolResult. Payloads, UUID count/order, getter order and errors checked.
  Five mutations caught: moving the call ID to the last part, swapping IDs,
  collapsing holes, changing provenance, and restoring the discarded singleton.
- Installed worker with real OpenCode Go/Zen SDK, synthetic Core callbacks,
  local text/PNG, and intercepted synthetic SSE (no connection to a provider):
  **39 identical normalized JSON-RPC frames (53,398 bytes)** and
  **6 identical local mock HTTP requests (8,345 bytes)** per pair. Four
  successful compactions, two cancellations while a callback was pending,
  invalid attachment/role refusal and ordinary reporting covered. In those
  runs the placeholder single-constructor calls went **36 → 0**; four actual
  checkpoint messages still used the normal one-part constructor. Normalized
  only generated IDs and fixture paths. No whole-process RAM/time claim.
- OpenCode suites: **104 passes per side** (55 model/worker + 49
  context/compaction/workflow); three specified model/selection, quota and
  overflow/resume integration tests skipped equally because there was no
  matching ready portable Core binary. Pi suites using the same shared
  constructor: **57/59/59 passes per side** across pristine/archive/latest,
  with no skips. No full Core/Portable/Desktop/GUI tests or real inference.
