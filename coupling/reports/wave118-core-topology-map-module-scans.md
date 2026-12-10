# W118 — Limit diagnostic topology map scans to the displayed slot

## Exact inputs and artifacts

- Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`; original tree `0de6d898279f6699b67db599c2fe49f5099446b2`.
- Dot inventory checked through `b69b61676c726013e3eee02442f4b7cdac337be3`.
- Standalone `core-topology-map-bound-module-scans.patch`: SHA-256 `859d90e535de56bc96593f94fefd69a49a8324b01923d0be01a1a3fcd3ace473`, tree `59bde7bdfb9b71e1f9abc80a5d999139cb865b98`.
- **Alternative only:** if Dot #0241 then #0289 are already applied, use `core-topology-map-bound-module-scans-after-0241-and-0289.patch`: SHA-256 `089ebf7cc215dc3cadb2373fcd82a955c1806844ba5a88ef7fb33e5d9c8437a8`, base tree `115c5df54662ccad2f554ad68237fe1edbf3c4ab`, result `662feb0a8a76d965463605b6cb999eeefd834bdb`. Do not apply both alternatives.
- Forward and reverse verified in a fresh index against each exact base; rustfmt and Git whitespace checks passed.

## Change

The plain diagnostic map (`/inspect/topology.map`, also the diagnostic block embedded in the Markdown report) scanned every module for each displayed slot's alternatives and once or twice for its selected module source. Core-built snapshots already sort module rows by slot. Verify that once, then use partition points to restrict each lookup to that contiguous slot group. Borrow the slices; no new map, sort, heap buffer, lifetime dependency, or output rearrangement. Allow arbitrary public DTO input: unsorted input uses the original full scan. The single-slot case also uses the original scan. The first source match, duplicate alternatives, stable slot order, missing selections, display cap and omitted count are unchanged. No HTTP contract, runtime permission, module resolution, registration, or graph construction changes.

## Evidence

`run-measure.sh` extracts the two exact render/helper sources into an isolated Rust fixture with stub DTO definitions and renders the full plain map in both implementations. A comparator counter includes the initial grouped check, per-slot binary searches, active-module scans and alternative filtering. Output bytes are compared for every fixture and order; rotating whole sorted groups also has no effect on bytes.

| Synthetic shape | Grouped before → after | Unsorted before → after |
|---|---:|---:|
| 1 slot / 40 modules | 82 → 82 | 82 → 82 (same degenerate order) |
| 6 slots / 24 modules | 300 → 213 | 300 → 320 |
| 30 slots / 600 modules | 36,060 → 3,085 | 36,060 → 36,640 |
| 120 slots / 3,000 modules | 720,120 → 15,041 | 720,120 → 723,095 |

Unsorted input pays only the failed ordering probe in addition to its original scan. Comparison counts are not CPU instructions, startup, or application RAM. An isolated timing witness is supplemental only (stub DTO and concurrent builds); no product timing or memory claim.

## Rejected alternative

The first candidate checked whether the final live text already matched before rewriting. Optimized A/B of the exact function on tight synthetic 256 KiB rows showed identical completion around 5.08 → 4.96 μs but late replacement 5.03 → 9.93 μs. Rejected instead of adding a full scan before every late correction. No live text changes in either patch.

## Native checks

- Standalone Cargo `+1.95.0 test --frozen -j2 -p proteus-core --lib --no-run --message-format=json`, verified Core target `fresh=false` from exact source path. `core::topology_render` 8/8 (including grouped vs deliberately unsorted byte parity), and `app_server::http::tests::inspection::route_inspect_topology_returns_json_and_mermaid` 1/1 with locally built synthetic reference/storage workers. The HTTP fixture includes the actual plain-map route. Standalone ELF SHA-256 `7c6a52b68225c35088242ade68b69d23cdc2bf46d452e8a1ff463af1253586e8`.
- Stacked alternative (after #0241 then #0289): identical frozen command from the separate exact source path, fresh Core target; 10/10 renderer including both previous changes and 1/1 native HTTP inspection. ELF SHA-256 `cdc261388d0911a03c5708cb02e0958abe3612773b6cbe1dd8866defece023a9`. A preliminary stale artifact was explicitly rejected; files were touched before the verified rebuild. No full workspace, model/provider, desktop or Portable runs.

[Счёт сравнений](../diagnostics/wave118-topology-map/counts.log) · [Вариант для серии](../diagnostics/wave118-topology-map/after-0241-and-0289.patch).
