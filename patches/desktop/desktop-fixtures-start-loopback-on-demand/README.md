# Do not start an unused loopback server in fixture preparation tests

The synthetic chat-spaces and native-terminal tests each include a test of the
filesystem-only prepare path. Both started the full HTTP/SSE fixture in setUp
and shut it down again without requesting it. Make that fixture lazy within
the existing test case; tests which access it still start exactly one server.
Register the directory cleanup immediately, then the server cleanup after
successful startup, so LIFO always closes the server first. Every test ID and
body stays as written, with unchanged scopes/credential checks.

Actual isolated local test sets before/after: all 11 chat-spaces and all 7
native-terminal FixtureTests passed, real loopback and disk. Changed sets
5.63→5.13s and 3.54→3.04s in one pair. Three interleaved prepare-only pairs per
file, instrumenting real fixture startup: 1→0 actual server starts per run,
~504→5ms each. No production/server code changed, no claim about application
runtime. The separate native-terminal detached-child RunnerTests were not run
and were not edited.

Применение: git am 0001-desktop-fixtures-start-loopback-on-demand.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: e78d181a9830709a9f9358f9880eaa1431a7d1ce
Дерево: b92d3f1e43bc1dba3aaea74b829209076aab8d05
Компонент комплекта: desktop
