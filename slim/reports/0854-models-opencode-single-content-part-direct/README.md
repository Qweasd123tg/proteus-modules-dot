# OpenCode model request: let the pinned SDK own singleton message content

Proteus staged every history message's parts in an array, even when a message
had only one part. The pinned OpenCode SDK already accepts a single part in
`Message.Input.content`; `LLM.request` delegates to `Message.make`, which wraps
that part in the native array. This change hands the actual part directly to
that existing constructor. Zero parts still use `[]`; a second part promotes
the collected content to the same ordered array as before. It does not skip
SDK schema validation, including the actual native `LLMRequest` and
`Message` constructors.

This is only a request-side staging change: the SDK result still has
array-valued content. Role mapping, metadata allowlist and canonical precedence,
decoded arguments, tool-name lookup, raw system instruction order, provider
settings/cache/headers, provider credentials, read order, stream ACK and
cancellation are unchanged. The collector does not assume an initial history
length: adding a second part while the first async part is read still results
in a two-part native message. No effect on Pi or the OpenCode compaction
implementation.

One file: +7/−3 product lines (+249 installed JS bytes), no new dependency,
schema, tests in product, or public options. This removes array staging on the
common singleton route; there is a cardinality branch for multipart inputs.
No process-memory, latency, or throughput claim.

## Exact application

The same patch was strictly applied and reversed on all three sources; a second
apply is rejected. No fuzz, 3-way, or manually edited patch. The historical
`full-stack.tsv` records 168 applied Modules patches and their exact trees,
using #0846's after-0841 variant and #0848 ready. #0849's installer patch does
not apply in that historical tree (obsolete installer previously removed);
optional work is not folded in.

| Source | Pre-patch tree | Patched tree |
| --- | --- | --- |
| Latest Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3` | `11d6db9db6fc6f40210194acf25e5764391cb2c5` | `023857e9f2b533df5f7f8e6f7787fd3c8b4e0098` |
| Archive through Dot `e4987d9873f5a147f01cc8d978d6e49050c33b80` | `b57fb586e48c505dfcdf1c1f6dd64714dba6e1a7` | `a3ea0616527352ed0c874631fb8a4b2a8de08eb7` |
| Pristine Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `101aed19aee71167edc853e197988f3f0ca40ace` |

## Evidence

- Installed worker with the **real @opencode/ai/@opencode/core 2.0.22 SDK**:
  local model schemas for Go and Zen, inert intercepted fetch/SSE, local PNG
  and text, retained cancellation and legitimate provider selection. **51
  identical normalized JSON-RPC frames (56,835 bytes)**, **10 identical mock
  HTTP requests (137,583 bytes)**, and **10 matched normalized SDK Message
  signatures (2,100 message rows)** per pair. Two histories each include
  1,024 singleton messages. The input-phase witness records **2,088 → 0**
  singleton staging arrays; the SDK output still normalizes all parts to
  arrays, including the 2 empty and 10 multipart inputs. Only fixture paths
  and generated IDs are normalized, not provider payload content. No external
  network or actual inference.
- **2,057** direct native request comparisons per pair, including 1,041 matched
  rejection paths. Cases cover 0/1/multipart in valid histories, signed
  metadata priority, future tool-name match, unmodified model options, async
  local file read with an appended part, cancellation during read, and the
  whole-history check before file IO. The pinned SDK accepts the documented
  scalar input and yields the same actual Message as the array form.
- Four mutations caught: lose first of two parts, omit empty content, allow
  legacy metadata to overwrite an authoritative signature, and restore
  singleton staging arrays. Installed JS matches the exact index; each
  package links the same 37,263 exact-lock dependency files. Native OpenCode
  tests **104 passes per side**, zero failures, and three identical
  Portable-Core skips: selection, quota, overflow/resume (matching Portable
  executable unavailable). No full end-to-end app run.
