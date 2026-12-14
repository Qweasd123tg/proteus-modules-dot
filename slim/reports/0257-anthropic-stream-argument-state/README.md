# 0257: One representation of streamed Anthropic tool input

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0257-model-one-anthropic-stream-tool-input.patch). Product +24/−30 (−6).

Keep either the initial JSON value or the accumulated partial string, not both fields. A first nonempty fragment releases the initial value before growing the buffer. Existing empty/invalid fragment handling, completion/error types, truncation and context-window handling are unchanged.

Five exact hunks on one file. Focused native compile of the real streaming code (Rust 1.95.0 and checked DTO blobs): 17 existing tests per side plus an A/B harness with 8,400 scenarios and 102,060 frames. Equivalent after normalizing only generated message/part IDs; also compared buffered text and capacity, typed errors and retained state before repeated stops. In this harness the block measured 144→120 bytes, not an application RAM measurement. No live Anthropic request or full build.
