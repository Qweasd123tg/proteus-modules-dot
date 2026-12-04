# Move the already-hydrated Metadata response into the wire envelope

Modules base: f7e3f0b3b656a3a70816d06605504eb021b2f8bd. Route the standard read_metadata operation through the same owned Metadata conversion already used for read_cache. Request decoding and concrete service validation are unchanged; expected-revision/metadata writes, source checks, response schema, projection negotiation and deadline behavior are unchanged.

Real v3 IPC against pinned Core SDK and exact B76 storage for JSONL and SQLite: 10 raw replies per backend matched byte for byte, including missing keys, NULL values, legacy metadata, tombstones after ordinary CAS deletion, invalid key errors and a 512 KiB nested payload. Empty document and JSON NULL are distinct in the same way. No live data used.

Isolated native response Value construction with a 512 KiB leaf: 527,096 to 1,359 B additional local peak, same output. Wire transport still serializes the final response; no whole-process RSS or latency claim.

Применение: git am 0001-read-metadata-move-reply.patch
База: f7e3f0b3b656a3a70816d06605504eb021b2f8bd
Коммит: c9042b302aa6d3e973f3e434d4e6516aadacb12b
Дерево: 5b658fa479d7303312d523eccf04d2c1f4526181
