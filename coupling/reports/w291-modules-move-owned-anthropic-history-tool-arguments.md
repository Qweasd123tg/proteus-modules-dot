# W291: move retained tool-call argument JSON into the next Anthropic prompt

Target Proteus-harness/Proteus-modules f01caab3a939fe7ba415e4a6e95f6d6478331cdb; Dot c78a400. The native Anthropic request encoder owns every historical message and its content parts. For a function call, json! converted the already-owned argument Value, its name and ID back into fresh Values. The patch moves all three into the provider's tool_use object, preserving the original insertion order type/id/name/input. Only that branch changes. It still uses parsed args, not raw_arguments, still rejects unsupported/freeform calls, still groups roles and still delegates settings/cache/transport/stream shaping to their original code. No tool invocation, RPC, credentials, external service, or live provider used.

Native model-pack request/parser subset passed 35/35 each on stock, patched, and stack #1412+#1418+#1424+W291 (not full model-pack/workspace). The test fixture compares the final serialized bytes to an independent expected body with mixed historical roles and intentionally different raw args. Includes nested objects, arrays, JSON scalar/null, escapes and Unicode, repeated calls, and bodies with/without normal stream flag. 126 independent allocator samples: 7 input shapes × 2 wire modes × 3 builds × 3 repetitions. Strict clean, reverse, and stack application passed.

| Local nonstream encoding phase | Before | After |
|---|---:|---:|
| 64 KiB text in one historical argument: extra peak building provider Value | 69,803 B | 3,294 B |
| 2 MiB text, same phase | 2,101,419 B | 3,294 B |
| 2 MiB, cumulative bytes requested in that phase | 2,102,253 B | 3,666 B |
| 64 historical calls × 2 KiB, cumulative requests in that phase | 271,791 B / 1,115 | 48,771 B / 411 |
| 2 MiB source, peak across body construction **and serialization to bytes** | 4,197,667 B | 4,197,667 B |

Phase figures are from the Rust allocator, above an entry baseline that already includes the owned input and fixed oracle. Moving the tree saves a second traversal/allocation during projection; the encoded-byte buffer still dominates for a large prompt, so this is **not a 2 MiB process peak, PSS, latency or application idle improvement**. Native Rust model-pack linked with matching cached dependencies; no networking. SHA-256: ready.patch 847980963a0b4018a7e2cf9a79c864a65564312e70dc8647c550c3af563e57ea; receipts.json dc427d4ff76c3b05b1c3a912ec33f8562a20b1f93bc8802523470a34d29e5e6d.
