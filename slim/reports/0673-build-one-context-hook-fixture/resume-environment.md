# ARCH147 · Что мешает проверить Codex Resume на стенде

Отдельная диагностика к #0669, **не исправление** и не дополнительная проверка функциональности патча про подготовку контекста. Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`, Core `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`, тестовая серия #0474, #0522, #0616, #0620, #0630, #0633, #0641, #0647, #0654, #0660, #0669, дерево `3cb5b444b155e89efa269c238597e34029e5bb17`.

Из 58 сценариев `codex_model_resume` в предыдущем сравнении до и после #0669 стабильно падали 22. В 13 случаях прямо в отчёте об ошибке виден отказ `bwrap`: `loopback: Failed to create NETLINK_ROUTE socket: Operation not permitted`. Ещё 4 — отказ ОС при вызове `UnixListener::bind` для `crash-gate.sock` в `crash_recovery.rs:86`, до проверки восстановления. У пяти не хватало прямых свидетельств: файл не найден или ожидание истекло.

## Как установлена причина оставшихся пяти

Дважды запускали эти пять сценариев по одному с `cargo test --locked --offline -p proteus-reference-module --test codex_model_resume -- <имя> --exact`, задав корень закреплённого Core в `PROTEUS_TEST_HARNESS_ROOT`. Для каждого процесса создан отдельный временный каталог. До его автоматической очистки наблюдали синтетический `journal.jsonl` на чтение. В первом проходе находили строку с идентификатором вызова и текстом отказа, во втором разобрали результат вызова в JSON. Не подставляли собственный инструмент, не меняли параметры изоляции, код и журнал.

- `stream_recovery::cancellation`: `cancel_after_partial_checkpoint_stops_next_stream_attempt`, `cancel_while_stream_open_preserves_early_tool_and_closes_provider`. Оба раза на обоих сценариях не найден файл эффекта (`cancellation.rs:171`).
- `stream_recovery::early_execution`: `completed_tool_executes_before_terminal_sse`, `early_tool_survives_later_disconnect_without_reexecution`, `early_tool_survives_sse_idle_timeout_without_reexecution`. Оба раза у всех трёх истекло ожидание содержимого файла (`early_execution.rs:46`).

Во всех пяти наблюдался один и тот же отказ: `call_id=call_before_stream_retry`, `ok=false`, `bwrap: loopback: Failed to create NETLINK_ROUTE socket: Operation not permitted`. Вызов должен был дописать `x` в `sse-retry-effect.log`. Его результат записался как отказ, поэтому тесты не увидели ожидаемого эффекта. **Всего 18 отказов при установке изоляции и 4 отказа создания Unix-сокета.** Это объясняет симптомы на данном стенде, но не доказывает прохождение на другом.

Отдельное плавающее падение `denied_exclusive_call_releases_the_next_reader` в эти 22 не входит: в ARCH146 `journal changed during snapshot capture` встречалось по одному разу из семи запусков с каждой стороны. Не относится к запрету сокетов. Безопасный следующий шаг — запустить исходную полную цель на Linux с работающими `bwrap` и Unix-сокетами, а совместное чтение и запись отдельно воспроизвести с контролем порядка. Повторным чтением ошибку не маскировали.
