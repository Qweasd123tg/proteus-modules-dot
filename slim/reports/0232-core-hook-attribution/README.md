# 0232 — Model hooks retain only one attribution owner

Core `f39b64d1ba4894127571ffea32c156d0037a9b8b`; SHA-256 `9b1fc64c22fd630124b2dae15d0ddeba9e78dca1be9fbf707fdc189f37523a87`. All hook-binding callers supplied the same attribution already held by the model execution binding. Remove the independent private copy and read from that binding. Model/tool scope, RequestOrigin, weak and strong hook references, admission, cancellation and journal contracts remain separate. Product −6 lines.

Three scoped runs on each side: 81 stock tests plus one matrix with 128 scenarios per run. Trace/order yielded 34,114 identical bytes each side. With the synthetic registry/model, size_of BoundModel fell from 664 to 592 bytes on this build; that is not PSS or a memory benchmark. Cached contracts differ in the HookResponse deserializer, which the harness did not invoke. No full Core or on-disk journal suite.
