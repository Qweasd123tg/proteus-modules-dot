# Keep one prepared list of accepted Codex tool calls

Modules base: `91a9ddf41da92bc3720e672ee2e234ab393bae83`.
Result tree: `dc0c53ff83ca6ac06aa8d5efd53b38c0b2a387d3`.

Apply in Modules: `git am /path/to/modules.patch`. The clean application matched the source tree.

- Remove the repeatedly materialized execution list. Accepted calls have one owner shared by history checkpointing and dispatch. Local rejections retain their original positions.
- Keep original-request visibility before adaptation, raw argument handling, host authority, mixed-batch serial behavior, permissions, ordering and cancellation. Neither the model transcript nor protocol changes.

119 exact coding-workflow native tests passed both alone and with #1299 applied. A new fake-host test covers rejections at the beginning, between calls (including adjacent rejections), and at the end. In a separate actual-code A/B with an inert fake host, all-accepted, mixed, all-rejected and empty scenarios matched in requested execution, returned results, persisted history and bound calls (excluding newly generated result-binding IDs). Four accepted test calls with 128 KiB synthetic payloads each used 18,569,571 → 17,514,627 allocated bytes over preparation, checkpoint and dispatch; 624 → 566 allocations. This measures transient allocation traffic in the fixture, not application RAM. No external model, real tool, release packaging or Portable run.
