# 0267-anthropic-stop-rules

[Patch](../../ready/0267-model-remove-duplicate-anthropic-finish-mapping.patch).

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. Production +40/−53 (−13). Convert Anthropic stop strings to the canonical finish reason once; reserve a special case for the context-window error at exact HTTP 200. Keep when the failure is emitted, precedence of opaque content checks, and the existing difference for tool-use with no calls in batch versus stream.

Exact eight-hunk reversibility, and checked with #0257 on either order. Focused Rust 1.95.0: 53/53 clean and 53/53 stacked, each comparison matrix with 1,080 batch and 5,184 SSE sequences. Byte/event comparisons normalize generated IDs and separately check their continuity. HTTP status and stream are fixtures; no live requests or full workspace build.
