# 0253: Remove redundant client owners in four Core drivers

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0253-core-own-process-client-in-adapter.patch). Four nested Arc wrappers removed in ContextBuilder, ContextProvider, Hook, and Workflow. Lines +11/−11. The outer catalog owner and shared ComponentBroker stay in place. Model and Tool adapters keep their ownership needed by streams/completion.

Exact eight-hunk round-trip on three source blobs. A native focused stand ran the real constructor and call-site slices with a local broker fixture. Three per side, 134 observations each, matching bytes across success, constructor errors, capabilities, calls, shared lifecycle and cancellation. The fixture's constructor allocation hooks saw one fewer allocation per changed type. No whole-process memory claim, real module worker, or full Core build.
