# Prepare process-agent fixtures once for the Core install smoke tests

The two adjacent exact filters both need the same installed Core executable and
the same dev Storage and Reference fixture builds. Pass the two named Cargo
targets and two exact libtest names in one runner invocation. Require each
test's success line, not a generic libtest success banner that accepts zero
matching tests. Log both in collaboration-process.txt. Do not change earlier
smoke phases, test contents, preparation, or installation.

Actual retained libtest binaries list exactly the same test on each target when
both exact names are passed. Offline Cargo unit graphs: 244+244 separately,
243 shared, 245 combined; after normalizing positional graph indices the
recursive dependency/root signatures match the union exactly. Existing runner
fixture trace on stock and carried versions: ten positive comparison pairs
under default and independent fixture overrides, same paths/env/flags, same
missing-Reference error. Default preparation calls 4→2; Cargo test calls 2→1.
Exact shell subset syntax and five isolated argv/log cases verify quoting and
nonzero exit, both-name success, either individual missing, and zero tests.
Full install smoke, release build, and elapsed CI savings not measured.

Применение: git am 0001-core-install-smoke-prepare-agents-once.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: bb2787b0f02c71ebca774e4dd0c57a3fca5df379
Дерево: 39eea13b181aa49f3b3af486c9c887c362b6567c
Компонент комплекта: core
