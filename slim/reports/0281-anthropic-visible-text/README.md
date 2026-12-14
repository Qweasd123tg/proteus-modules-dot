# 0281-anthropic-visible-text

[Patch](../../ready/0281-model-share-anthropic-visible-text-projection.patch).

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`, apply after **#0257, #0267, #0275** for the exact tested blobs. Physical −8 lines, of which −4 outside test imports. Batch and stream share the same final conversion to a nonempty canonical text part. The reusable sanitizer remains independent of DTOs, stream delta handling and ordering stay in the stream code.

Focused native Rust 1.95.0: 43 existing checks per side and one A/B. Matched 1,710 batch replies, 4,740 SSE traces, 33,654 outcomes, including 474 UTF-8 split points and 1,576 oracle cases. Generated IDs normalized and their continuity checked. No live HTTP or full worker. Exact stacked output blobs verified independently.
