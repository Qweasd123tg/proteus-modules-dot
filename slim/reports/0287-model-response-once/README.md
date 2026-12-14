# 0287-model-response-once

[Patch](../../ready/0287-model-share-single-response-stream.patch).

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. Product +10/−12 (−2). Replace three identical one-event wrappers with a private function used by Fake, Anthropic and OpenAI. It uses the same futures_util::stream::once. Providers still choose their modes and handle errors first.

Seven exact hunks. Focused Rust: 672 A/B cases including 48 one-event streams, 496 failures before acquiring a stream, alternate streamed paths, and Fake's real deltas. Completion/size hints/repeated poll matched. HTTP and provider responses were fixtures, not live operations. Git source checked clean and with #0275/#0281; no full worker run.
