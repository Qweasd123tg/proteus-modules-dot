# Anthropic: reuse final content slots when appending tool-role history

**Source**: Proteus-modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; checked against Dot `868f3411ff351392ada24a2ebd27ade2323315bc`. No permissions, tools, actual provider execution, or public ABI changes.

The encoder already merges tool-role results into the final Anthropic user turn. When that turn has enough spare vector capacity, placing the result in a separate temporary vector and then moving it was unnecessary. The patch writes there directly only when no older batch is pending and the destination can hold even the conservative upper bound (the number of canonical parts). It neither preallocates nor guesses how many parts are results. Other situations keep the original path, including consecutive batches which grow once at flush. Empty tool messages still produce no wire item, and ordinary text in tool-role messages stays ignored.

This is a workload-specific change, not an improvement to every agent turn. An earlier local version always appended straight to the destination. It made a 512-result burst after a user message request 36,504 extra allocator bytes through geometric growth; that variant is **not** included.

**Whole request-encoding function, synthetic history, Rust global allocator, before → after**. Counts include allocator/reallocator requests only during encoding, not history construction; bytes are cumulative requested, not live, RSS or PSS.

| Input | Calls | Requested bytes |
|---|---:|---:|
| 512 adjacent user/result pairs, coalesced to a single provider turn | 9,754 → 9,242 | 1,125,125 → 977,669 |
| 512 tool messages in one burst | 6,169 → 6,169 | 708,979 → 708,979 |
| One user message followed by 512 results | 6,177 → 6,177 | 746,582 → 746,582 |
| 512 assistant/tool pairs | 16,403 → 16,403 | 1,669,731 → 1,669,731 |
| 512 alternating ordinary assistant/user rows | 6,674 → 6,674 | 615,999 → 615,999 |

**Behavior and stack**: 10,000 four-message histories, 6,561 exact serialized bodies and 3,439 exact errors. Mixtures covered adjacent and empty Tool records, successful/failed results, inline synthetic image data, non-result parts on Tool, System between results, Assistant mixed with a ToolResult, Developer, empty User rows and unsupported ordinary opaque payloads. No tool or external API was called. 13/13 native targeted tests on baseline and after; also 13/13 on prior and after stacking #0572, #0621, #0655 and #0774's after-0655 variant. One source diff applies and reverse-checks in both configurations. All four output SHA-256s: `3f60ab23866e848ed21d86f344292cf43ad0d5c74c86a30f77bd46d90dbc3da5`.

**Checks**: The isolated suite called the actual `to_anthropic_request_with_cache` using Rust 1.95 and Core request/part/shaper sources from the Modules lock's revision `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`, linking the prior dependency/domain rlibs; this was not a full Cargo build. Reproduce with `run.sh MODULES CORE DEPS DOT` and its companion probes. Existing upstream native test: `cargo test -p model-pack moved_message_arrays_preserve_provider_json_bytes_and_merged_roles`. No end-to-end worker, speed, Desktop or model benchmark.
