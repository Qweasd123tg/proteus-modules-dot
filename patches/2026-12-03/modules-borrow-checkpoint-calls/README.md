# Reuse ordinary tool calls when preparing the history checkpoint

Modules base: `91a9ddf41da92bc3720e672ee2e234ab393bae83`.
Result tree: `c73ee1315b907f12fac0de42a322def2dce8ffaa`.

Apply in Modules: `git am /path/to/modules.patch`. A clean apply reproduced the result tree.

TurnScaffold borrows the existing slice when all calls are ordinary. Previously it cloned every complete call into an intermediate vector and then built the same durable bindings. Mixed batches still run the original meta-tool resolution/omission path. This leaves the checkpoint authority and format, raw arguments, order, and per-tool visibility/permission policy unchanged.

118 exact coding-workflow native tests passed. An isolated comparison ran both stock and patched projection code through the real checkpoint builder, with an inert fake host and no tool or model execution. In ordinary, mixed, empty, and invalid-meta cases, serialized history and execution-call data matched (newly generated binding IDs are per-run and were excluded). In the ordinary case, three synthetic calls with 256 KiB argument payloads each allocated 16,557,782 → 15,768,862 bytes from invocation until the checkpoint finished, eliminating about 770 KiB of transient allocation. This is allocation traffic in the fixture, not process peak or app RAM. Modules uses its locked Contracts revision; no full Portable package was built.
