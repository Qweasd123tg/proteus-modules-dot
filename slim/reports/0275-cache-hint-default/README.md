# 0275: One default rule for provider cache hints

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0275-model-share-provider-cache-hint-default.patch). Product +11/−16 (−5). Remove a dead form-specific helper. Anthropic and OpenAI share the bool/default rule, but keep their distinct key selection: only Anthropic accepts its legacy alias when the canonical key is omitted. Explicit null or malformed canonical value does not consult the alias. Strict validators, transport and caching policies are untouched.

Three exact source hunks. Focused native Rust 1.95.0 on clean Modules gave 39/39 tests and byte-identical generated bodies (4,096 Anthropic and 512 OpenAI). Includes 64 profile combinations, malformed and alias inputs and strict Codex rejections. Source application checked with #0218/#0245/#0250/#0264, not rerun natively on that stack. No HTTP, account profiles or warm-cache measurement.
