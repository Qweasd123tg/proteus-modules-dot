# Typed local tool adapter: remove legacy JSON roundtrips without changing wire

Research handoff to the Core/module-runtime owner. No product code, SDK, contracts, pins, shared Forge, or app branches changed.

## Pinned source and real route

Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c (AGENTS e1de9a2f464cb7f7cb11f3216701c4f7b65cbe27).
- components/module-runtime/src/exports.rs blob 35509ac33ec87d3a58c2f2f56028c8ae0e8924d4, tool dispatch 397–424 and finish_legacy_json 844–853.
- components/module-runtime/src/lib.rs blob 84273a538cb9446102c754de9488ecc991d99849, private NativeToolInvoke type.
- components/file-tools-module/src/main.rs blob c7dca5a8f59c17f014932a76944adcf6f9fa31c7, bound native adapter.
- tool/file-tools/src/write.rs blob b3106faf9d3fd1de70ca9bf2761b17f44ea54e09, native_invoke and write_content.
- tool/file-tools/src/util.rs blob c399eca238acf91223ac7eb24a7a67778bd00aee, parse_invocation (current DOT variants preserve ingress decoding).

Core 6b35ec528b44cf42c3fcd17206ced1f26d0efea5.
- crates/proteus-core/src/process_adapters/tool.rs blob e8460280191d83045d6e62cf27a920e9bfa5a024, ProcessTool::invoke 131–177 constructs typed borrowed request and invocation host.
- crates/proteus-contracts/src/tool_support.rs blob 76585567bc37f38cbcd9b6a202fb1a1b65552081, ToolCallDto/parse_call/parse_invocation_context.
- crates/proteus-content-types/src/tool_result.rs blob 86b47a07828b57d0b27f4be50331f5a9240abebe, typed ToolResult with deny_unknown_fields.

On the real module route the SDK already parses worker frame into Value and module dispatch decodes ProcessToolInvokeInput. The selected tool index is validated by catalog. For legacy tools, dispatch then:
1. Serializes typed input.call into call_json and drops input.call.
2. Serializes cwd, attribution, skills, and binding.module_config into context_json.
3. Constructs invocation-bound ToolHostBridge and invokes tool.invoke_json.
4. File-tools parse_invocation decodes call JSON and drops it, decodes context JSON; ordinary tool then uses owned typed args.
5. Tool emits JSON String; finish_legacy_json parses it into ToolResult, drops raw, and serializes ProcessModuleResponse<T> into Value for normal SDK transport.

Existing native write_file path proves local fast-path design is supported. Admission is intentionally narrow: exact name write_file, Function surface, no raw_arguments, args object exactly two entries with string path/content; all other shapes return None for legacy fallback. Native invoke accepts &ProcessToolInvokeInput and returns Option<ProcessModuleResult<String>>. It still runs finish_legacy_json and does not receive ToolHostBridge. The recent cancellable edit_file cannot use this hostless adapter without losing its explicit invocation Stop checks. The borrowed write_file payload also remains owned by input through commit. Do not expand the hostless route casually.

## Measured representation size

Actual pinned ToolCall/ToolResult values; two roughly 1 MiB strings old/new in a legal edit request and a roughly 1 MiB text read result, using compact serde_json. This is local worker roundtrip only, not transport bytes saved or app speedup.

| Fixture | Decoded edit text bytes (old+new) | Legacy call_json | Legacy result_json, 1MiB text |
|---|---:|---:|---:|
| ASCII with LF | 2,097,140 | 2,188,477 | 1,094,336 |
| Quote/backslash/control-rich | 2,097,144 | 3,844,921 | 1,922,558 |
| Unicode with LF | 2,097,150 | 2,287,957 | 1,144,076 |

Legacy ingress must logically hold encoded call_json and decoded argument payload together while parsing, about 4.09 MiB ASCII or 5.67 MiB escaped, excluding maps, decoder scratch, capacity slack and allocator pages. Typed ingress can directly transfer ownership of the decoded strings already present. For output, legacy raw JSON and decoded output similarly overlap during parsing, then decoded result and encoded Value overlap; typed egress removes the entire intermediate JSON String and parse, but still uses existing Value encoder and transport serialization. No peak RSS/PSS claim; these are payload lengths, not allocation counts or exact resident peaks.

## Minimal safe architecture

Use a private stock-module typed adapter with owned input and **the same** invocation-bound host/config. One possible shape: result containing either handled typed ToolResult or unconsumed ProcessToolInvokeInput for the exact legacy fallback. No new public process protocol, wire field, permission, tool identity, feature negotiation or cap. The native selected tool must already be the same catalog-approved export; preserve exact module ID/config and invocation host lineage. Construct terminal_publish using the existing capability and negotiated feature prior to typed dispatch. Do not bypass Core hook/policy/approval/attribution, raw_arguments/history semantics, host cancellation/deadline, terminal authority, workspace containment or atomic publication. Use the same typed ToolResult/ProcessModuleResponse serialization; the old legacy parser's deny-unknown-fields shape remains the reference. Noncanonical surface, raw arguments, extra/missing/bad argument shapes and unsupported tools fall back with untouched input; do not silently preprocess or reinterpret them. For edit/write, use existing pre-commit cancellation and staged file cleanup semantics; cancellation once commit starts remains outside the guarantee.

Start with one canonical edit/write route, retaining the shared business implementation rather than implementing tool semantics twice. Then consider large read/search replies as typed ToolResult, retaining exact output, content, metadata, timeouts/errors and byte limits. Existing native write-file route can migrate first to the host-capable owner model; no need for a general raw-frame or protocol rewrite.

## Test gates

Actual old/native and candidate local dispatch with the same catalog, config, host, cancellation, output and error fixtures: normal small/full near-cap Unicode and escape-heavy write/edit/read, missing/wrong-type args, extra args, Freeform and raw_arguments fallback, unknown module/tool, host callback/terminal capability, malformed legacy result JSON, hook/policy denied calls with no side effect, cancel before/during staging and before commit, commit races treated as before, same ToolResult response/wire/order and file bytes. Serialized byte counts and source phase timings only; full native runner and actual process memory/CPU/whole tool latency on first agent's machine before merge.

## Small controlled phase benchmark

Actual-contract direct rustc -O harness links the pinned native contract/serde_json artifacts already compiled in debug mode. Seven A/A+B batches, CPU5, 12 calls per batch, same owned fixture cloning in both arms and exact output/arg parity. These debug-dependent timings are diagnostic, not release or application latency estimates.

- Ingress additional re-encode/decode CPU medians: ASCII 37.5/37.5 ms; escapes 194.2/168.3 ms; Unicode 44.2/43.3 ms. Typed carry is below coarse CPU tick resolution (wall ~0.14–0.16 ms including fixture clone).
- Egress additional local serialize/parse/Value construction: ASCII 17.5/15.8 ms; escapes 105.8/107.5 ms; Unicode 30.8/30.0 ms. Typed Value construction is below coarse CPU tick resolution (wall ~0.12–0.13 ms, including fixture clone).

Exact benchmark source main.rs SHA256 c7f18ae6ae136c6d3423f41a44065093e19b8ec055ab01e8105d49e5903a253b; cpu.txt SHA256 33dc1c6d5a6e3ccd8bf4718026c122edcc9b72c14d9876ab760ac2f754a86034.

Separate release proxy: pinned stock serde_json 1.0.151 optimized preserve_order artifact, exact same compact JSON wire lengths as actual ToolCall/ToolResult above. This measures Value→String→Value versus carrying the owned Value; not the exact typed DTO path, not an application benchmark. CPU5, 7 A/A+B batches ×60, medians CPU ms:
- 2 MiB edit args: ASCII 5.0/4.0, escapes 36.5/36.5, Unicode 8.5/10.5.
- 1 MiB read reply: ASCII 3.33/3.17, escapes 20.17/18.83, Unicode 4.5/4.5.
- Carry-only clone controls ≤0.167 ms by coarse CPU ticks. Exact Value equality verified for each fixture.
