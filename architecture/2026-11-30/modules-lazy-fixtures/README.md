# Modules tests: resolve the pinned Core checkout only for fixtures that need it

Base: Modules `b476a8cca8f0906455753014622d8fbdc08e7899`.
Apply `modules.patch` in that checkout.

The runner previously resolved the entire workspace graph with
`cargo metadata` even for an explicitly selected independent package. It now
skips that extra command for plain explicit selections with no Core-source
fixture owner. The known owners are `rg-search`, `model-pack` and the reference
aggregate. Full, default and complex selections keep the previous metadata
request. The existing storage preparation, hook setup and final Cargo command
are unchanged. Cargo still validates and resolves its own dependencies.

On the local Linux cache the stock tool-only run stopped while metadata tried
to fetch an uncached Android-only dependency. The patched
`scripts/test.py -p file-tools -p git-tools --lib` ran 39 Rust tests offline.
Three Python tests cover independent, Core fixture, broader and full selection.
The rg-search native suite passed separately with the real pinned source
provided directly; the unchanged full metadata step for that fixture owner
remains blocked offline. The broader Python installer suite still has the same
missing `node_modules` failure on stock and patched checkouts. No app runtime or
general offline claim.
