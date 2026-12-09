# Git extension: do not rescan occupied lanes from slot zero

Base: Extensions [9b9334bd](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477); deduped against [Dot 0d73fa2c](https://github.com/Qweasd123tg/proteus-modules-dot/commit/0d73fa2c69276b4a26e59df7bdda9e2648ccb427). In `packages/git/src/graph.rs`, the old allocator examined every earlier occupied slot each time it allocated a new lane. Track one lower bound on the next free slot per graph (one usize). Closing incoming lanes lowers the bound to at most the lowest newly freed slot; opening a lane never creates an earlier empty slot. The candidate is inclusive, not pre-consumed: a terminal commit may leave its chosen slot empty. Finish resets the bound when it closes the remaining lines. No row/edge storage, output order, palette, displayed lane clamp or protocol change. This accelerates slot *selection*, not traversal of commits (#0340), rendering or Git I/O.

On the exact one-file Rust implementation (1.95.0, native `rustc --test --edition=2024 -Dwarnings`), the five stock tests passed in each of four builds: unmodified, patched, #0340 only, #0340→new. Native differential checked ordered dots/up/down/colors for 3,075 deterministic DAGs both with and without #0340; matched. Standalone operation-count fixtures inspected **2,096,128 → 2,047** candidate slots (2,048-parent synthetic merge and 2,048 separate tips each with the same unloaded parent). This is an input-dependent predicate count, not a whole-history time, application PSS or FPS result. No ordinary Desktop/native-window run. Linear histories usually have one lane and will see little benefit.

Application, reverse, exact byte comparisons and rustfmt passed separately on the pristine and previously patched file. Source blob 7f3a1b1c1b590523c0b7db6283db21538a01b3b0 → 5487c3c123415c3a655a76e490b93c76014f83d5; with #0340, 1b3efc44c38249e2c2c0b6da8ba67d3fd77a6d40 → a575b747574881b1d31056eb7435af827db7091a. Production diff SHA-256 da3887bacf458b20fc62ff9611dc2c7268121b9d690f849c0c5a6a010d23640f.

Reproduce in a temporary checkout at the pinned revision: copy the unmodified file as `before.rs`, apply the candidate (after #0340 if included), and copy the new version as `after.rs`. With `compare.rs` (reused byte-for-byte from the #0340 differential harness) and companion `probe.py` in the scratch directory:
```sh
rustc --test --edition=2024 -Dwarnings after.rs -o graph-tests && ./graph-tests
rustc --edition=2024 -Dwarnings -Copt-level=1 compare.rs -o differential && ./differential
python3 probe.py "$(command -v rustc)"
```

[Patch](../ready/0379-extensions-git-free-lane-lower-bound.patch) · [probe.py](../diagnostics/git-free-lane-probe.py) · [compare.rs](../diagnostics/git-graph-lane-occupancy-compare.rs).
