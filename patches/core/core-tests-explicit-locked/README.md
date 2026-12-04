# Do not pass the required Cargo lock flag twice

The test runner injected the `--locked` flag even when the caller already supplied
one before the argument separator. Cargo rejects the duplicate, sometimes after
fixture preparation. Keep the lock by default, preserve the order of the
caller's options, forward the libtest tail unchanged, and leave intentional
duplicates, preparation, and failure propagation to their original owners.

Stock Runner Python suite passed before/after: 19/20 tests. The added regression
checks a Cargo and libtest lock in one invocation. Actual Cargo 1.95 was called
offline by the stock/candidate runner against an inert std-only local crate
using `--unit-graph` mode (no workspace build). Six cases each: default, one lock,
explicit duplicate, tail only, Cargo+tail, and frozen. The two valid caller-lock
cases now pass, duplicate errors are byte-identical, and all successful graphs
match the default. Mocked fixture preparation remained unchanged.
No speed claim for an already valid command.

Компонент комплекта: core

Применение: git am 0001-core-tests-explicit-locked.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 816fe0b5a664d704b2990113b1326b7358a0f816
Дерево: 7734a7cab9966bc9444cb1e79c935e7aed68b94e
