# Prepare subagent transcript captions and typed links once (B91 Desktop)

Exact Desktop base `80b2900c514c694345208111067547eba3a7893a`, one production file `src/ui/chat/thread.rs`. Saved task rows no longer build a synthetic full transcript subagent value to feed the header. Live progress and saved task results feed the same row from borrowed source variants. The role obtains its final shared label directly; the saved description reuses its capped buffer, keeping the existing second trim when a cut introduces trailing whitespace. The live whitespace-only and empty-body distinctions remain. The opaque child ID is owned only when a row has an actionable link; a decoded task's owned session moves into the handler, while a live durable session is cloned only once after the same absolute-path check. The handler still emits the same owned tuple on every click, and the canonical task detection, typed decode/identity, permissions and IPC are untouched.

Native focused GPUI A/B draws the exact subagent row and actual icon mapping (inert Spinner, tooltip caption shell and disclosure styling). Evidence covers each ordinary status family, malformed and relative locations, live and historical paths, connected/disconnected, retained Unicode/CRLF/scalar-limit behavior and repeated real click dispatch. Shape/click trace `44895e9b9714f8e2` and 1,470 caption/status combinations `1b7b34d0e8be36d1` matched across both retention modes. Six focused tests passed in each A/B cell. Full Desktop test source passed metadata-only typecheck. No full renderer/tooltip process, actual child session opening, wall-clock UI latency/FPS or app RAM measured.

| Nine row preparations, warm fixture | Allocation calls old→new | Rust allocation bytes old→new |
| --- | ---: | ---: |
| Saved unbound task | 193→139 | 38,589→37,590 |
| Saved valid link | 190→136 | 38,395→34,723 |
| Saved valid link, long role and description | 243→180 | 66,681→54,243 |
| Live valid link | 136→127 | 38,801→38,747 |
| Live unbound | 108→90 | 31,860→31,482 |

Counts include building the inert child widget. Whole app memory is not inferred. Strict full B91 queue and both-order checks with footer/tail patches #1446/#1483 passed (see `queue.log`). Reproduce with matching warm Rust/Desktop build env and `PIN_DIR=/workspace/scratch/3ba0fff8d310/work-upstream-2315/fresh-1000 python3 native-fixture.py`. No shared checkout changes, GitHub/CI, or full app assembly.

Применение: git am 0001-desktop-prepare-subagent-card-once.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: d2b43295f6e98af7cca4c06f652d1cfbecbddb08
Дерево: 2956f2bb4a614dfe9a98cb5e30a0bd52c425f7b3
Компонент комплекта: desktop
