# Wave 86 — один Core-тестовый бинарник, две границы владения

Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, Dot `60f223114627fe4eceba58e33be1ceb62d3003eb`. Проверка исходников и план нативного допуска, без компиляции.

**Не объединять барьеры.** Watcher должен закончить уже допущенный read, даже когда **весь AppServer** освобождён. В Wave85 используются один временный TOML, явное отсутствие модели и компонентов, ручной `Polling::controlled` и локальный oneshot прямо перед семантическим чтением. Каталог должен сохранить **AppServer и старый provider**, пока старые `RuntimeSnapshot` и tool inventory освобождаются при смене поколения. В Wave76 барьер находится внутри фактического context_provider/v4 `catalog`, после входа Python-fixture через Component v3 и до ответа. Замена IPC на in-process oneshot перестанет доказывать жизнь ProcessExportClient/Broker, а общий session/workspace/barrier склеит противоположные ожидания владения. Оставить отдельные временные папки, владельцев, clocks и контрольные сигналы. Переиспользовать только Cargo target/cache и тестовый ELF на дерево; общей fixture-платформы не нужно.

## Минимум: три точных фильтра, две версии дерева

| Фильтр | A: только диагностические патчи | B: те же проверки + оба кандидата |
| --- | --- | --- |
| `app_server::profile_watch::tests::dropped_session_is_not_owned_by_pending_profile_observation` | RED: именно `profile observation held the closed session`, штатное завершение первого read и отсутствие повторного | GREEN: Weak уже мёртв до release; второго read нет |
| `app_server::profile_watch::tests::controlled_profile_observation_keeps_error_and_recovery_debounced` | GREEN | GREEN: стабильная ошибка и её сброс только после второго прохода, без дубля, epoch прежний |
| `app_server::http::tests::addons::pending_addons_catalog_does_not_retain_unrelated_profile_generation` | RED: барьер достигнут, reload завершился, но `old snapshot retained by catalogue` | GREEN: старое поколение/inventory освобождены при ожидающем IPC, старый provider отвечает, новое поколение отдаёт другие настройки |

Эти результаты **ожидаются, не наблюдались нативно**. Отсутствие Python/ELF, timeout, поломка протокола, нулевое число найденных тестов и неверный epoch не являются RED-доказательством. В каждом фильтре должна быть реально запущена одна проверка. Каталог использует тот же `addons_snapshot`, что и HTTP handler, но не поднимает socket; это не HTTP/GPUI/Portable допуск.

## Что потребуется на стенде

Core в этом SHA закреплён на **Rust 1.95.0**. Полный исходный workspace с неизменённым Cargo.lock; path-зависимости Core: `proteus-contracts`, `proteus-session-semantics`, `proteus-module-protocol`, `proteus-process-host`. Нужны offline crate sources, C toolchain/linker (ring). Watcher не требует процессов; каталог запускает только `python3 -B` с `tests/fixtures/process_blocked_skill_catalog.py` и стоковым `examples/modules/component_runtime.py` (Git blob `32cc106bf49c82d652dacb2b4ff32f0d1b1c02f0`, stdlib). Не нужны reference-model/session-storage ELF, внешние checkout произвольных модулей, модель, Node или сеть. Более широкий стоковый тест `addons_http_manages_real_skills_plugins_and_mcp_without_a_model_or_turn` уже требует reference/JSONL, его не включать в минимум.

Когда стенд готов, один раз на дерево:
```sh
cargo test --locked --offline -p proteus-core --lib --no-run --message-format=json-render-diagnostics
```
Брать `executable` из compiler-artifact с target lib Core и `profile.test=true`; выполнить три команды `<executable> --exact <filter> --nocapture` в исходной копии с доступным fixture. Сохранить staged tree, SHA бинарника, версию инструментария и результаты. Прямой Cargo уместен здесь: `scripts/test.py --lib` при исполнении этих тестов без `--no-run` готовит лишние Reference и JSONL. Не менять sandbox ради fixture. При сверке cargo/rustc отсутствовали в PATH, ни установки, ни сборки не было.

## Проверенное наложение

Из текущего Dot прочитаны повторно W75 `4e71b8c709f6cf293b0d047db727837397ec0443`, W76 `72310fdb6322ca7489865e7f69fba4c70b9bd3c7`, W83 `d0c52a53cb1d2ac0e41101103fe15720a40bac5e`, W85 `0c7695b267c38439640f56e4db3f15cb11601f6a`. На шести затронутых путях: `git apply --index --check`, наложение, проверка whitespace и обратное применение в обоих проверенных порядках; исходные байты/режимы вернулись. Пересечений с 30 точными ready Core патчами по путям нет. Thin base `0c9477d7f348b728fe4fbcdeb8afe926099e0e30`, A `35517f360e312bff11bd451b903646b8c9d3726a`, B `cf491c6a775f0689b1607f6fa3d73002a23f1497`. Это не полный source tree и не native pass.
