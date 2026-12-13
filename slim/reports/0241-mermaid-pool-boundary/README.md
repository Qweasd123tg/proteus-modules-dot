# 0241: Keep the Mermaid renderer pool independent of the host

Base: Proteus-desktop-extensions `2664fbd16f94a5598762f21eda6d19690dc65659` (also applies to the identical source file at the shipped pin `1b91644625bd3e3ca947abdfcefbb7ac8e49a059`). Independent of #0219. [Patch](../../ready/0241-extensions-remove-mermaid-pool-render-adapter.patch).

The extension now prepares the validated request key and handles the transient root. The pool receives only a view and a checked key; it no longer takes `Host` or `Surface`. Deletes one private forwarding method, with 21 additions and 28 deletions in production. No protocol, manifest, cache policy, or public SDK changes.

Evidence:
- Exact source replacement and reversal on the current GitHub blob, 2/2 hunks. Independent application and reversal with #0219 in either order.
- Four native variants (baseline/candidate, with/without #0219), each 13/13 stock tests and six direct ownership error cases. The 16 seeded SVG stdio traces used the stock Rust entry point and SDK: 344 inputs, 288 responses, identical 49,284 output bytes. The unseeded executable gave the same eight expected error replies and rejected protocol 4.
- Checked input language and both size limits before cache lookup; independent owners, theme, content acknowledgement, preview fallback and repeated render. No Node-backed diagram rendering, no GPUI, and no whole-app performance claim. Native checks used rustc 1.95.0 without the SDK HTTP feature; this was not the pinned release toolchain.

For the stock tests on an exact checkout: `cargo test --locked -p extension-mermaid-render`. Use extension protocol 1 for the current SDK.
