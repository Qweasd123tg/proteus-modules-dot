# 0250-tool-result-content

[Patch](../../ready/0250-model-share-tool-result-text-and-images.patch).

## One text/image policy, two wire formats

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`, **apply after #0245** for this exact OpenAI source. Production +33/−35 (−2). Keep provider-specific block shapes and image errors. Items without images remain strings; when images exist, keep the text first even if empty. Anthropic now moves the ID directly into the final JSON map.

All 980 comparisons matched before/after in focused Rust 1.95.0, including JSON order, error text, and post-call state in the OpenAI rejection path (252 cases). An extra 98 checks exercised ownership of the Anthropic ID. All three exact resulting Git blobs matched the native candidate. No full provider request, network, or application run; no memory improvement claimed.
