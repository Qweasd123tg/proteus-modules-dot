# Proteus Rust source inventory, 2026-12-12

Four exact upstream main pins are in summary.json (not a single packaged build).
Count: physical lines of tracked `.rs` files, including blanks and comments.

| Scope | Physical Rust lines |
|---|---:|
| Everything in the four snapshots | 1,071,684 |
| Desktop vendor tree | 500,097 |
| Extensions experiments tree | 68,473 |
| Remaining source across the four repositories | 503,114 |
| Of that remainder: obvious test/bench paths | 166,072 |
| Of that remainder: other paths | 337,042 |

The last number is not shipped production LOC: it includes inline tests, examples and other code not distinguished by this path-based heuristic. Directory membership does not prove runtime use. Desktop patches dependencies to local vendor crates; excluding them in this table does not mean they can be deleted. Extensions' root workspace lists SDK and packages, not experiments; that alone does not rule out other build or research use.

Run `python3 count.py` from a directory with clones named core, modules, desktop and extensions containing the four pins. Patches under slim/ready are measured separately by exact diff; this stock baseline does not include them.
