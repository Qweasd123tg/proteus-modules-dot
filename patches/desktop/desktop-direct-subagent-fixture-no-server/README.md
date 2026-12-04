# Keep the direct subagent-fixture regression offline inside the process

The exact appends=1/3 test uses direct binding/append/completion methods and
never calls its HTTP server or SSE stream. Do not start a background thread
or enqueue an unused auth/bootstrap snapshot in those two subcases; close the
bound, unused socket directly as other direct fixture tests already do.
No changed production logic, test assertions, paths or other test bodies.

All 10 existing tests passed on disk before and after, with real loopback for
the tests using it. In 8 interleaved direct-case pairs: 1007→5.4 ms wall,
7.0→5.4 ms CPU, exact final fixture child trees and IDs on both paths. Four
independent unchanged wire tests additionally preserved 17 request/reply pairs.
This is only the test harness, not the agent runtime.

Применение: git am 0001-desktop-direct-subagent-fixture-no-server.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: fe080fbba917ba93a5fbf3d114a9becdfe022142
Дерево: 8024e24f1ef4aa2a75d3945a7a72439e429a097f
Компонент комплекта: desktop
