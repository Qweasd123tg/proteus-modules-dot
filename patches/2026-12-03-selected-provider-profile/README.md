# Core: use the selected provider profile for display

Base: Proteus-core `58ccd1f3a261ae2a01167a0a4b6d0ac8cf2052a9`.

Previously the config display and model picker resolved a selected provider alias by building an owned execution `ModelConfig`, then discarded its streaming and reasoning settings. Both now borrow the profile from a single alias resolver. Execution still builds the same owned configuration through that resolver. No worker call, schema, runtime model selection, provider ordering, or validation is changed.

Apply with `git am /path/to/core.patch` in Proteus-core. A clean apply reproduced tree `8ee300273d23f640d4a686c1a82af5389c0f2242`. The regression verifies priority and deduplication when aliases resolve to the same model, and the existing fallback order for absent, blank and unknown aliases. Existing local/discovered HTTP configuration integration tests are part of the Core suite. This is not a general latency or memory benchmark.

Verification on Linux: 788 Core library tests passed, 4 ignored, including real local HTTP configuration and fixture worker tests.
