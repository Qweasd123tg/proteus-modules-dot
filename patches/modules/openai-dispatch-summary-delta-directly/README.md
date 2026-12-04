# Dispatch OpenAI reasoning-summary deltas directly

Both Responses summary delta types emit only a text string. They need neither the allocated copy of the event-type string nor the generic lookup for item_id to tool call_id. Dispatch them next to the other text deltas. The extraction block is unchanged. Standard/fallback text, result parsing, tool argument aliases, failure classification, authorization and execution remain untouched. No new API or permanent test.

Exact Modules source with warmed dependency bridge, optimized rustc: 14 unchanged narrow adapter tests and a differential test passed in both builds. One Core integration case did not link in this bridge; no actual provider, HTTP, Desktop or Portable run. Both reason-summary aliases with payloads absent/null/nonstring, empty, short, Unicode and ordinary longer inputs, and a previously registered alias were checked. All 19 serialized fixture events matched byte-for-byte, including the separate tool arguments control (no tool execution). Two normal 6-byte delta fixtures request one fewer Rust allocation: 13/936 B → 12/899 B and 13/926 B → 12/894 B. The control is unchanged (16/965 B). If a reasoning event coincides with an existing call alias, it also avoids the unnecessary allocation of the alias string/field, still emitting the same text.

Eight alternated optimized native runs pinned to one CPU, 120,000 full decoder iterations per size in each run, exclude network and event serialization. Results overlap across representative 1/6/32-byte payloads, around 2.1–2.4 µs per event in run medians; the patch makes no latency or peak-RAM claim. A/B allocator logs and input/output hashes are external evidence, not added to the product.

Both orders with the previous B52 stream ID change apply strictly and produce the same tree.

Применение: `git am 0001-openai-dispatch-summary-delta-directly.patch`
База: `f7e3f0b3b656a3a70816d06605504eb021b2f8bd`
Коммит: `530fc8ecdbf431170956b36d8c5eb34e53b50b26`
Дерево: `00d3317d66b38bcf7cf56c843d182128f953d415`
