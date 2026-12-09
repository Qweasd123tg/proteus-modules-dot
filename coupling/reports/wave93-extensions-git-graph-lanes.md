# Git extension: remove the backward commit scan from merge layout

Extensions main: `9b9334bd89178befdd56abb57e3757fe5f511477`; production source `packages/git/src/graph.rs`, Rust 1.95.0 (edition 2024). No change to Git history loading, wire formats, SDK or UI schema. Only the pure `graph::layout` called by `packages/git/src/history.rs::rows` changes. Source blob `7f3a1b1c1b590523c0b7db6283db21538a01b3b0` → `1b3efc44c38249e2c2c0b6da8ba67d3fd77a6d40`; production diff +6/-6. Before choosing a merge bend,
a foreign incoming column tested whether any earlier commit used the destination lane in `[curve_row, row)`. Previously the history slice could be scanned once per incoming edge. Now each allocated physical lane remembers `last_commit_end`, the index immediately after its most recent **commit dot**, or zero if unused.

Proof: at entry to `add`, `row == commits.len()`; all old indices are strictly smaller. The interval contains a matching commit exactly when `curve_row < last_commit_end`. This also handles `curve_row >= row` and an unused lane without special cases. Read the **chosen destination** slot, not the incoming column; publish its new end only after processing the incoming edges. Emptying/reopening a slot must *not* reset its marker. The logical slot is not the displayed column, which is later clamped to 63. Arithmetic: this is a vector of nonzero-size pairs, so its representable length cannot reach `usize::MAX`; `row + 1` is representable. The marker is one additional usize field per allocated lane; there is no extra per-commit field.

Checks: `git apply --whitespace=error-all --check` plus forward, byte comparison, reverse check and reverse byte comparison on the exact file; `rustfmt --edition=2024 --check` clean on both. Stock tests compiled directly from the unmodified/modified production files via `rustc --edition=2024 -Dwarnings --test`: 5/5 on both. Separate differential witness compares every ordered emitted lane, color, up/down segment (from, to, color) for 3,072 deterministic DAGs plus empty, 130-parent wide merge, and 1,027-row late crossing: 3,075/3,075 equivalent. On that last synthetic graph, a separately instrumented old closure visited 1,025 entries versus one new marker comparison. This is an operation count, not a timing, PSS or frame-rate measurement. No full extension binary, Desktop render or GPU check in this gate.

To repeat in a temporary directory: put the pristine and patched graph.rs there as `before.rs` and `after.rs`, save the [differential witness](../diagnostics/git-graph-lane-occupancy-compare.rs) as `compare.rs`, then:
```sh
rustfmt --edition=2024 --check before.rs after.rs
rustc --edition=2024 -Dwarnings --test before.rs -o before-tests && ./before-tests
rustc --edition=2024 -Dwarnings --test after.rs -o after-tests && ./after-tests
rustc --edition=2024 -Dwarnings -Copt-level=1 compare.rs -o diff-check && ./diff-check
```
