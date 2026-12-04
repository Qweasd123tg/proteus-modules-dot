Core: the fixed Runtime Mermaid diagram now emits its nine or ten nodes directly, without two temporary maps or separately formatted output lines. Stable IDs, line/edge order, warnings, escaping and HTTP output remain byte-identical. The plain and general Mermaid views are unchanged.

Native render/response proof: 3 tests twice, 896 byte-identical snapshots per format and 96 Hyper status/header/body pairs. In the 16-tool fixture, allocation calls 181→63, local peak 4.26→2.60 kB, 11.71→3.97 µs in the first series. Synthetic escaped 1.18 MB output: formatting peak 8.18→5.81 MB. Renderer-only, no full-app memory/speed claim. Strict apply with the exact active Core queue in both orders.

Применение: git am 0001-core-write-runtime-mermaid-directly.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: f70e7994bc0d4b78fb9c439d2d092f7bb6d91cc0
Дерево: 1d279a93faaf1e9689e26c4aedcd81aee6262e45
Компонент комплекта: core
