# Core: one provider list per builder, one task snapshot per build

Base: Proteus Core `550603155239238fdf73777d53d77f327d1e7a71`. Apply `core.patch` in
that checkout. This is independent of the SDK/module changes in #1050–1053.

- The builder owns one immutable list of configured providers. A build shares
  that list instead of cloning its Vec, provider IDs and each provider handle.
- A build owns one immutable task/scope snapshot. Each accepted provider call
  holds a reference to that snapshot for its async lifetime, rather than
  copying the full task string and path on every callback. The initial
  context.build request still owns its wire input.
- Exact first-match lookup, unknown-ID handling, per-build attribution and
  cancellation scope, provider signature, JSON-RPC and slot boundaries are
  preserved. Builds do not share a task snapshot with one another.

The patch removes repeated copies, not all allocations. One Arc allocation
holds the context per build. Application latency and memory were not benchmarked.

`broker_probe.rs` is an optional reproduction, not part of the production
patch. Append it to `crates/proteus-core/src/process_adapters/context.rs` in
a scratch checkout. Point `PROTEUS_SNAPSHOT_CONTEXT_WORKER` at the independently
built shipping `proteus-context-pack-module` (Modules
`b476a8cca8f0906455753014622d8fbdc08e7899`), then run
`cargo test --locked -p proteus-core --lib snapshot_probe` on either arm. The
probe runs two builds together through the native broker, checking task and
execution scope isolation, first-match routing, and unknown-provider fallback.
It uses synthetic strings and no model/network.
