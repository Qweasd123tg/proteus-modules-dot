# Skip unused snapshots in the native history test fixture

For a supplied synthetic transcript, the fallback 600 generated rows were
deep-copied and immediately discarded; the fixture now asks its base for an
empty placeholder and installs the same supplied object after the same checks.
For generated single-page history, the fixture still produces the same rows
but deep-copies only the 26 it keeps. Default paged history and the long-tools
path keep their successful semantics, no new policy or test coverage change.

The exact five existing HistoryTests pass before and after with real loopback
HTTP/SSE (repeat and rooted native disk checks). A 10-mode constructor matrix
with a fixed clock confirmed same generated records, flags, supplied-object
identity, and validation ordering/messages for odd input. 32 interleaved
constructor A/B per case: generated unpaged 5.86→2.13 ms; supplied 62 rows
7.10→0.09 ms, supplied 50k 7.43→1.67 ms. Default unchanged work
(5.98/6.24 ms noisy single series); full five-test suite not faster.
Traced incremental constructor peak for supplied synthetic 50k input:
939,080→15,137 bytes (existing caller data excluded). This is the Python
test stand only, not Proteus application or runtime startup/RSS.

Применение: git am 0001-desktop-history-fixture-skip-unused-rows.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 793b03e93b466f41ed989eb85cd518111635c74f
Дерево: fabc6dd09d3cd95af65d9179a8231102b7a066b7
Компонент комплекта: desktop
