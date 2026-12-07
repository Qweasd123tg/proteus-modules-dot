# E2d63 Core: optional second turn in the installed synthetic fixture

The standard selected writer still admits one text turn. Only the Linux
`private-installed-e2d56` fixture can opt into one additional turn after
admitting the exact worker. The second turn is not offered if the confirmed
history only has room for one successor (sequence 1023 of 1024).

This changes the initial internal budget, not the per-turn rules. Opening a
turn consumes one slot, a valid terminal receipt advances the boundary, and
an uncertain attempt leaves the live writer closed to new turns. The patch
does not change startup dispatch, protocol, HTTP, tools, shutdown or ownership.

Exact source verification: `856140918a5daf7d6b35017a5d1caae38f7bd268` →
`5114cbeb3da6613a9dd38dae65f77b81abc8daa8`; forward, reverse, one touched
file, whitespace and Rust 2024 formatting checked. No native build or test
run in this lane; use the separate fixture entry and native evidence.
