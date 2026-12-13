# 0202: Desktop — share tab geometry between layout and pane locks

Base Desktop `19d44da359ef4827deb4bca2c02649a86b19e731`. Standalone or with #0196 and #0200. Locking uses the same split lengths as layout; drops a temporary vector per ancestor plus redundant traversals. +39/−52 product lines. Arithmetic and public contracts unchanged.

Rust 1.100.1: 86 stock tests on each of eight combinations, plus 972 external cases per combination (72 persistence, 608 close/transfer, 292 geometry). External traces including floating-point bits were byte-identical. All six stacked orders produce the same tree; strict apply/reverse and formatting checked. No native GPUI run, FPS or memory measurement.
