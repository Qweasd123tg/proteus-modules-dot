# Core: штатная проверка упрощённой сводки каталога

Core upstream `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`. Точный Core+25 `3ee46c7dea4176c2cc494342d0e3165409fa3b73` с исправленным #0275 → кандидат SHA-256 `7ea0f69217a1bc86574dae8cc1f70bcaa4fdffe5f5f2a6322ccd6ca48c6604c0` → Core+26 `adbebf051b0caba2979a7181cc035ee0e3bc9d70`. Строгое применение и обратный `git apply --index --check --whitespace=error` прошли; checkout совпал с индексом. Cargo.lock не изменён (Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`).

Rust 1.95.0, `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run` пересобрал Core за 1м20с. В двух штатных тестах без изменений исходников использован этот новый ELF, изолированные HOME/XDG и сверенные локальные фикстуры.

| Штатный тест | Итог | Что проверяет |
|---|---:|---|
| `session_summaries_join_durable_activity_and_scope_drafts` | 1/1, 0,30с | Сохранённая и живая история, сводка черновика и Unicode-выдержка, область рабочего каталога, статус активности. |
| `sessions_route_lists_uncached_and_stale_candidates_without_replay` | 1/1, 0,13с | Маршрут `/sessions` не требует восстановления ради старого или отсутствующего кэша: созданная выдержка и нулевая сводка без кэша сохраняются. |

Это совместимость маршрутов на точном cumulative tree, не прямой штатный тест отдельных веток authoritative/provisional excerpt и не замер обхода строк или всего приложения. Полный suite, реальный провайдер, внешний HTTP, Portable и публикация не запускались. Тёплый target оставлен на Core+26.

Контрольные суммы:
c8142153adc6a11e013d708768172861c640703dc5f6b24799a450afb5c52761  no-run.log
e7f95eba13531ad8ec8e7ce732f1c3b448d49b98bea79c6639a77e7c858c982a  session_summaries_join_durable_activity_and_scope_drafts.log
194df5e868bd23ff154019d17678b5f6f32bec3f3ed978c4ae1cbfadd48f9dee  sessions_route_lists_uncached_and_stale_candidates_without_replay.log
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
35d26daa7ff4d36851fed65b92ff1a20a55d9b979bf713047185ee7c4b8f1433  trees.log
Новый ELF: 221c4ae15d11d5eb6b4cf32a50999d20e29065dfdcac47018d4e421f0ecc7d7c
