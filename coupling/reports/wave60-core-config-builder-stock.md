# Core: штатная проверка общей проекции активного провайдера в Config Builder

Вход: Core upstream `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, опубликованный стек Dot `74564469427da5040c12c0545170962b8e2b7e70`, Core+26 `adbebf051b0caba2979a7181cc035ee0e3bc9d70`. Проверен единственный локальный патч `core-share-config-builder-model-provider-projection.patch`, SHA-256 `2b46e522098a2f4c6340c40e41d623d5429d033dc2bf965f42849502971f100c`. Строгое применение и обратный `git apply --index --check --whitespace=error` прошли, Core+27 `73d6795dbd8ca60853521b96eed75144c2752f25`, checkout совпал с индексом. Cargo.lock Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19` не изменён.

Rust 1.95.0, `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run` пересобрал Core за 1м28с. В новом ELF выполнены два неизменённых штатных теста с временными HOME/XDG и проверенными локальными фикстурами.

| Тест | Итог | Что проверяет |
|---|---:|---|
| `model_definitions_and_exact_role_choices_round_trip` | 1/1, 0,34 с | Редактор модельных определений и назначений ролям: TOML и JSON, псевдонимы, сохранение и повторная загрузка, сохранение иконки регистрации, отказ при удалении используемого псевдонима. |
| `saving_model_definitions_preserves_registered_connections` | 1/1, 0,11 с | Правка определения оставляет подключённый фиктивный модельный модуль, его конфигурацию и запись на диске. |

Число чтений карты провайдеров не замерялось штатным тестом; факт выбора одинаковой модели в двух представлениях при расходящихся alias/export проверен отдельно в авторском изолированном fixture. Сетевые провайдеры, внешний сервер, полный suite и публикация не запускались. Тот же warm target сохранён на Core+27.

Контрольные суммы:
b82a64f717a99da7716b5bfac9b190e1651354e958e615e5ce68649a1b4d5d02  no-run.log
d58fb9f161787dddb8e60d282151c194f74b1dfce52417b6d2ca669d025529fc  model_definitions_and_exact_role_choices_round_trip.log
d43d5b50656ce61a4552b437ba9f522c3e47c636d52889ac069c99a03d644213  saving_model_definitions_preserves_registered_connections.log
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
73d96f7560bd231f90fe652fc76711dc666d75713f54604fff81e8c95649a6e0  trees.log
Новый ELF: c09690a1e2549f4b37dc9d4b9f10656fd37795f9830a90e6be777e5a03aa4e61
