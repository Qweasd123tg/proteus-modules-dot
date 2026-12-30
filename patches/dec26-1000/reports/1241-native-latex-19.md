# #1241 — полный нативный LaTeX crate на свежей TUI ревизии

Base TUI 4803a720d221f10d0d9c88b2f0606684d6597782, detached isolated current tree with selected client.rs/panel.rs stack, #1235 test-only fixture and exact #1241. layout.rs hash 677ee8d0ddb7a0d318558fedd35d68cd2542e4eb, patch SHA256 10d5c4e8f4cf35b68d28b8d4898d86cf50b42cb4ad2a67fa37fb162c11b6b00c. Actual repository Cargo.lock, official Rust 1.100.1, pinned OpenTUI v0.9.15 host, CARGO_BUILD_JOBS=1, CARGO_INCREMENTAL=0 in scratch. Command cargo test --offline --locked -p opencode-latex --lib -- --test-threads=1. 

```
test result: ok. 19 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 11.06s
```

This includes actual native host/render parity, styled cells, TypeScript transcript fence matching, sideways scrolling, new legal max explicit space case. Earlier source-native 4/4 and 2128 comparisons in #1241 report. Exact objdump on source-native release bench-v2: old main::old::layout_node at0x3d0f0 size0x3698, suffix loop 0x3d6d0–0x3d6e2 (current discriminator checked after layout at0x3d635); new layout_node at0x36dc0 size0x35f4, current-space test 0x3731a equal jump0x37320→0x37440 bypasses retained suffix loop0x37390–0x373a1. Source guard really removed repeated suffix lookahead. hpack same size. No whole UI/agent speed claim. Fresh integration TUI binary build then 155 corresponding tests still underway. Report only.