# Core: borrow a single structured text part for the catalogue preview

The canonical preview already borrows raw error/output fields before trimming. One nonempty structured text part also formats verbatim, so borrow it for the same bounded trim rather than constructing the full display string. Keep formatting for empty, mixed, JSON and media results. No preview selection, limit, response, or storage change.

Proof: actual production function and pinned Contracts formatter, 14 tests each and 672 byte/capacity comparisons. A 1 MiB multibyte text part lowered local measured peak allocation from 1,049,219 to 643 bytes, and median function time from 45.7 to 0.426 µs on this fixture. Full trailing whitespace still requires scanning and timing overlapped; local peak went from 1,048,681 to 6 bytes. No whole-app PSS or HTTP timing claim. The B36 adjacent preview packet applies in both orders.

Base Core: 5f47abc619b0086c0a09ab52d82eb2e65f59977a.

Применение: git am 0001-borrow-sole-structured-preview.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: f2ebd537370ae4fa88e481464cf352355bb64ad1
Дерево: 03b3d19ff45cc0f508a6ea40def76811ee592d67
