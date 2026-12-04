# Project only the requested catalog range (B89 Desktop)

Exact Desktop base `80b2900c514c694345208111067547eba3a7893a`. Standard Settings Catalog only. The list renderer now iterates the same live catalog item/status projector to the end of its requested filtered range instead of building a full temporary Item Vec on every GPUI measure and visible-range callback. Page rendering still gets the complete statuses for toolbar totals, overview, details and selected entries; the style/count pass no longer stores a redundant Vec of shown references or runs the shown filter behind the overview. Existing keyboard navigation, receipt matching/order, disabled states/actions, query normalization, schema and install/access rules are unchanged. No cache, version counter or captured old model is introduced.

Native A/B uses real GPUI UniformList measurement, scrolling and host draws with inert fixed-size row widgets, actual status projector, filters, source order, receipt lookup/provenance and local metadata predicates. It covers top/middle, Unicode multiword search, category/source scope, updates, profile-scoped component receipt, loaded-source reorder and fresh receipt changes, no results and overview. No network, actual install, real app window, full app linking, FPS, or RSS measurement. The existing catalog tests are compiled and run in the same focused harness; full patched Desktop test source was typechecked with existing frozen dependencies. `queue.log` includes strict full b89 queue and both-order keyboard patch #1464 coapplication.

`proof.log` reports requested Rust allocation bytes and Linux thread CPU for the named callback stage only (seven trials, 15 prepared operations per trial). Fixture is 4,096 entries across four sources, mixed installed/broken/detached/update/available statuses with 60 receipt rows, except the explicit small control. Allocation counts are after warming the native element arena and include inert row widget construction; these are allocation requests, not an RSS/retained-memory measurement. Near-end and no-match controls still traverse their needed prefix/all eligible rows; the real no-result page does not build the virtual list.

Reproduce by sourcing the local Rust and frozen Desktop build env, then `PIN_DIR=/workspace/scratch/3ba0fff8d310/work-upstream-2315/fresh-1000 python3 native-fixture.py`. `native-typecheck.sh` builds only metadata on an isolated source shadow. No GitHub, CI or shared source edits.

| Callback range | Item projections old→new | Rust bytes requested old→new | Thread CPU medians, modes 0/1 |
| --- | ---: | ---: | --- |
| 1-row measurement | 4,096→1 | 295,673→761 | 1.112/1.125 ms → 3.25/1.23 µs |
| Top 12 | 4,096→12 | 303,566→8,654 | 1.141/1.205 ms → 41.0/18.8 µs |
| Middle 12 | 4,096→1,212 | 434,672→139,760 | 1.139/1.161 ms → 0.659/0.616 ms |
| Filter, top 12 matches | 4,096→122 | 318,071→23,159 | 1.266/1.245 ms → 0.198/0.177 ms |
| Near end | 4,096→4,094 | 304,936→10,024 | 1.113/1.182 ms → 1.092/1.094 ms |
| No match, exhaustive control | 4,096→4,096 | 726,916→432,004 | 4.644/4.395 ms → 4.078/4.192 ms |
| Tiny 12-entry catalog, 6 requested | 12→6 | 5,654→4,790 | 9.18/6.31 µs → 12.63/5.55 µs (overlapping ranges) |

Five focused tests passed in all four A/B/retention cells. Row order, status, identity, chosen entry and scrolled offset native trace matched `a716a57e8134b515`. Overall catalog-page cost still includes the full status/count pass; the table is not a speedup of the whole catalog or application.

Применение: git am 0001-desktop-project-catalog-visible-range.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: 55682d07fe6e80cb2f179697489ee08b8f2ba7fc
Дерево: 8b2c764cf176b46af6f1b8a9511c593421ac43e7
Компонент комплекта: desktop
