# TUI: three independent source-only candidates

**Draft — source peer GO, native and measurements HOLD. Not accepted or numbered.** Baseline: `Proteus-harness/Proteus-tui`, branch `proteus`, exact SHA `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`. Each patch is independent and touches disjoint files. Strict forward/reverse source checks and independent source reviews completed; no native build or performance measurement. Recheck live base and locked dependencies before execution, use an isolated checkout, not production branches.

## Compact rail only

Full session project/location/VCS description computed for every tab although compact rows never read it. Skip only this detail projection; tooltip and full rail stay unchanged.

For 1000 cached named tabs one compact paint eliminates 1000 detail closures, 1000 location and project lookups each, up to 2000 name/detail String constructions. No measurements.

Patch: `compact-rail-detail-v1.patch`, SHA-256 `b15644c74ac8e34fd87b60e5c0eb84bb5979a8f44ca7a3d28de0ac12096fedb7`.

Native gate: tabs::rail::tests::compact_projection_preserves_titles_and_omits_only_the_detail; actual compact/full/tooltip/hover/drag A/B frame and memory.

## Horizontal strip only

New-session synthetic extra forces a complete clone of all tabs per paint. Reuse the Names cache's existing Rc when tab values exactly match and no drag. No extra owner/state; visible title reads remain fresh.

1000 all-named tabs ×60 same-source frames: 118000 old ID/title clone requests avoided after first paint. Equality scans and visible title reads remain. No measurements.

Patch: `horizontal-strip-synthetic-reuse-v1.patch`, SHA-256 `647142039fb7e34d211a36353e3dbe61ce8ce01ff56f4aff7b3f5ca63553f5c2`.

Native gate: tabs::strip::tests::synthetic_projection_reuses_only_exact_tab_values; actual new-tab/retitle/focus/hover/drag/scope/mode A/B and retained owners.

## Usage catalog presentation and selected snapshot only

Replace entire copied ModelInfo in each list row with exact display/selection snapshot (id/provider/name/free/context/first cost), no full catalog Arc retention. Public wrappers and current budget/provider reads preserved.

1000 matching models with 8KiB legal nested metadata each avoids cloning ~8MiB of metadata per row refresh; actual catalog varies, no measurement.

Patch: `usage-compact-target-v1.patch`, SHA-256 `a9675105befb1bb00bcffe9021baa56940456bf30dae37eba65e5896c9ac5590`.

Native gate: dialogs::usage::prompt_label_tests::usage_target_preserves_the_selected_snapshot; actual catalog replacement, duplicate/order/current budget selection and reopen lifetime; dense/sparse/ordinary memory+CPU.

## Remaining prerequisites

Authentic full local checkout absent. Full exact lock 203 registry versions, previous inventory 59 available/144 absent (no repeated scan); native OpenTUI graph not provisioned. For compact rail/native state no fake substitute. For horizontal strip isolated exact model+serde graph 7 registry versions, previous inventory 6 available, missing syn3.0.9 SHA d78c8dee4c7bf0e14673097256fed6142ce9d3b85a408189d07482442145823b. For mounted refit and Usage typed carrier exact API graph24, 14 available/10 absent: equivalent1.0.3/form_urlencoded1.2.3/idna1.1.0/idna_adapter1.0.0/serde_json1.0.157/smallvec1.16.4/syn3.0.9/url2.5.9/utf8_iter1.1.0/utf_types1.0.0. No substitutions. On user device prefer their existing exact native toolchain/provision, CARGO_BUILD_JOBS=1, narrow tests before real A/B, no general cleanup or pin changes.

No allocator/CPU/elapsed/memory/FPS improvement is measured for these three source-only candidates. Reject inconsistent UI or material ordinary regression. Do not merge or count until exact current native and controlled A/B gates pass.
