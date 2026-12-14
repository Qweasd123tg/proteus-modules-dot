# 0277-mcp-settings-projection

[Patch](../../ready/0277-desktop-lazily-project-mcp-settings-rows.patch).

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. Production +16 lines, tests −1. Remove the intermediate MCP row vector and repeated source classification. Search uses only the same names and package aliases; opening the MCP row still looks up the saved diagnostic state. Profile and package row variants are mutually exclusive, and still preserve duplicate name/order and per-row controls. This is local UI data flow, not authorization or MCP transport.

Eleven exact hunks. Narrow native Rust 1.100.1: 2,744 pages and 23,324 search comparisons, with identical row/empty/warning states, rankings, anchors and order. Search fixture's technical-state name lookups fell to zero; opening an actual MCP page still uses them. Inputs/graphics were fixtures with production methods; no GPUI, real MCP, or whole Desktop build. Search source hunk also applies after #0258/#0262; not a native stack run.
