# #0267: видимость результатов и эффектов в журнале Core

**5/5 штатных тестов прошли** на полном стеке из 24 ожидающих Core-патчей. Снимок Dot `f154c995639de4b4dcb1a1e1628d16ce2824f236`; Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`. #0267 Git blob `9f52b4e1853a0fa303c7063505f7b155fe111e5a`, SHA-256 `bf69266fa719a36b8815b42a166e76a270b27ce0244f9aa025656e142f9f60e7`. Точный 23-патчевый вход `d9b6c62ae8fe91255f16c1f577ea6e9d23a66aff` → `28d35a137885c78923c727d9b580f2032702b233`; наложение и проверка обратного наложения без принуждения. Меняется только `crates/proteus-core/src/app_server/transcript/journal.rs`. `Cargo.lock` неизменён, Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`.

Повторно сверены четыре `main`: Desktop `f4c129e9`, Core `0cfcafd8`, Modules `34051698`, Extensions `9b9334bd`. Проверялся только тестовый Core; это не проверка общей поставки.

| Точный штатный фильтр | Результат | Что покрыто |
|---|---:|---|
| `roots_lifecycle_dates_and_final_results_survive_the_render_frontier` | 1/1 | Финальный результат вытесняет промежуточный эффект; сохраняется исходная дата вызова, сравнение на каждом префиксе с заданным и незаданным live turn. |
| `late_final_results_and_hosted_card_updates_require_full_projection` | 1/1 | Поздний результат после эффекта/hosted-карточки требует полной проекции. |
| `nested_display_calls_remain_bound_to_their_root_thread_and_turn` | 1/1 | Вложенный вызов не теряет принадлежность своему потоку и ходу. |
| `failed_turn_recovers_model_text_tool_card_and_terminal_error_from_journal` | 1/1 | Текст, карточка инструмента и финальная ошибка восстанавливаются из журнала. |
| `denied_tool_lifecycle_and_uncommitted_response_match_at_every_prefix` | 1/1 | Отказ инструмента и ещё не зафиксированный ответ согласуются на каждом префиксе. |

Штатный тестовый ELF собран `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run` на Rust 1.95.0, с прежним тёплым target и без отладочной информации. Пересобрался **только proteus-core**, за 1м14с. Старый ELF удалён до сборки; новый имеет другой SHA-256: `e954dadec99fafdbf341b85ad2c97dc307ccd90dd242df0c370119709937abde`. Каждый фильтр исполнялся отдельно с `--exact`; остальные тесты не запускались. Тёплый target оставлен для следующей серии. Не запускались настоящие инструменты, провайдеры, Desktop, полная сборка, CI или публикация.

SHA-256 лога сборки `5bd5efee5c8df4bfa9883a4e8e07fcf021fc04c845802bb7bbacae638917ab05`; запись полных деревьев `db31bb57cc0b94ecf6e5bf895a57e9e95e2386de44f9b4b0329c1f6031eac094`.

