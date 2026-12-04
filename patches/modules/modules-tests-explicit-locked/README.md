# Do not pass the required Cargo lock flag twice

The test runner injected the `--locked` flag even when the caller already supplied
one before the argument separator. Cargo rejects the duplicate, sometimes after
fixture preparation. Keep the lock by default, preserve the order of the
caller's options, forward the libtest tail unchanged, and leave intentional
duplicates, preparation, and failure propagation to their original owners.

Stock Runner Python suite passed before/after: 14/15 tests. The added regression
checks a Cargo and libtest lock in one invocation. Actual Cargo 1.95 was called
offline by the stock/candidate runner against an inert std-only local crate
using `--unit-graph` mode (no workspace build). Six cases each: default, one lock,
explicit duplicate, tail only, Cargo+tail, and frozen. The two valid caller-lock
cases now pass, duplicate errors are byte-identical, and all successful graphs
match the default. Mocked fixture preparation remained unchanged.
No speed claim for an already valid command.

Компонент комплекта: modules

Применение: git am 0001-modules-tests-explicit-locked.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: 62870201b27233fed33e77da8511a660749170a2
Дерево: 325ad6419a334d7daeb39eb7acc0948e6ae05c1c
