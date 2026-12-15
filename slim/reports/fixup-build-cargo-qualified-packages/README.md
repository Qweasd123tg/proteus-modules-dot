# ARCH143 · Modules · Версия пакета больше не прячет тесты хуков

На этой базе `scripts/test.py -p proteus-reference-module@0.2.0 --test claude_command_hooks` успешно завершался после **3 тестов Rust**, пропуская все **33 теста Node**. Те же тесты без версии шли полностью. На проверенных формах с версией теперь проходят оба набора. Это исправление тестового инструмента: `scripts/test.py` +34/−6, `tests/test_runner_fixtures.py` +35/−3. Код, время запуска и ОЗУ приложения не менялись.

**Порядок.** `Proteus-harness/Proteus-modules@f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` → #0474 → #0522 → #0616 → #0620 → #0630 → #0633 → #0641 → #0647 из `Qweasd123tg/proteus-modules-dot@d5e555f2772d20a062a5cb2da3e0539e9574ac09` → этот патч. Core из lock-файла: `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`. SHA-256 патча: `00177fc37106012157d7cb86ec9b69fdcacc296cf6c46f24097658892699f67e`. Строгое применение, проверка пробелов и отмена: `c26f68b92b32ad27e00de99f1ae43ebfa38d424b` → `605159af8b5eb4af3dcfa92f73fc9f93d31362db` → исходное дерево.

## Почему не обрезать строку после @

Версия может не совпасть, а в графе может быть одноимённая зависимость. На отдельном примере `cargo pkgid -p name@0.2` сообщил о неоднозначности между участником workspace 0.2.0 и зависимостью 0.2.1, хотя `cargo test` выбрал участника. Сопоставление строк тоже разошлось с Cargo на пробелах рядом с меткой сборки.

Вместо собственного разбора SemVer скрипт берёт **ID участника**, не зависимости, из того же `cargo metadata --locked`, который уже требовался для такого запуска. Для локального селектора с `@` или `:` проверяет через `cargo tree --locked --offline --depth=0 --prefix=none --format=member` два ключа: этот ID и исходный аргумент. Только один общий корень позволяет использовать обычный план пакета. Самому `cargo test` по-прежнему передаётся исходная команда, в том числе фильтры после `--`.

**Цена и границы.** На каждый такой селектор с известным ID добавился один локальный запуск Cargo, без сборки. Для обычного `-p имя` его нет. Неизвестный пакет, явный `--manifest-path`, отсутствие сведений об участнике, ошибка дополнительной проверки, пустой, неожиданный или неоднозначный вывод оставляют прежнюю обработку селектора. Это не гарантия запуска Node при недоступной проверке или для произвольных URL и шаблонов. Если исходный обязательный запрос метаданных Core не удался, он, как и раньше, останавливает запуск.

## Что проверено

* Linux x86_64, Cargo 1.100.1, Node 24.24.0, штатный runner. 12 команд до и 12 после. В восьми случаях с `@` или `:` (полная версия, 0.2, 0; короткие и длинные ключи) раньше не было Node, теперь 33/33 в каждом. Rust: семь раз 3/3 и один точный Stop 1/1. Контроль без версии: 33/33 и 3/3. Дополнительно `model_exports` 5/5, `project_check_workflow` 3/3 и `--no-run` без запуска тестов. SHA-256 пяти собранных программ совпали. Сборка использовала готовый кэш внешних зависимостей, не бинарники workspace.
* На пяти малых стендах сравнили выбор фикстур с реальным `cargo test` для 440 пар «селектор × workspace». Совпали все: 52 запуска местного теста, два запуска одноимённой зависимости и 386 отказов. Покрыты стабильная версия, prerelease, build, их сочетание и тёзка в зависимостях. Отдельно в трёх парах с чужим манифестом (`--locked`, `--offline`, `--frozen`) прошёл только чужой тест, его lock-файл сохранился, локальный SDK не запускался.
* 25 дополнительных команд на Modules: три `--no-run`, справка, 16 отказов Cargo (в том числе 12 невалидных или неподходящих версий) и пять настоящих отказов Node через ошибочный `NODE_OPTIONS`. При отказе Node до Rust не дошли.
* В 24 парах с принудительным отказом упаковки проверена одинаковая команда сборки с версией и без. В 22 случаях запрошены все 22 бинарника, включая смешанные цели, `--workspace` и пустые/явные переопределения. Две команды для `model-pack` выбрали только session-storage. Это проверка выбора и остановки, **не** успешная полная сборка.
* На Python 3.12.16 и 3.13.5: 16/16 → 17/17 штатных тестов выбора, старые вызовы сохранены. С имитацией подпроцессов на каждой версии: 228 312 сравнений прежних маршрутов, 54 648 сопоставлений с обычным именем либо прежним внешним манифестом, 4 180 заведомо неподходящих и 6 160 смешанных вариантов. Дополнительно 3 240 случаев возврата к прежнему плану и 167 внедрённых отказов прежних шагов. Эти счётчики относятся к управляющей логике, а не к числу запусков Rust. Все Rust-тесты workspace и GUI не прогонялись.

## Повторить из корня Modules

На указанной базе с готовыми зависимостями Cargo:

```bash
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
export CARGO_BUILD_JOBS=2 CARGO_NET_OFFLINE=true RUSTFLAGS=''
unset PROTEUS_TEST_HARNESS_ROOT PROTEUS_TEST_MODULE_ARTIFACTS
unset PROTEUS_TEST_SESSION_STORAGE_MODULE PROTEUS_HOOK_SDK_ROOT PROTEUS_HOOK_TRACE
python3 -B -m unittest discover -s tests -p test_runner_fixtures.py
ref=proteus-reference-module
python3 -B scripts/test.py -p "$ref" --test claude_command_hooks
python3 -B scripts/test.py -p "$ref@0.2.0" --test claude_command_hooks
python3 -B scripts/test.py --package "$ref:0.2.0" --test claude_command_hooks
python3 -B scripts/test.py --package="$ref@0.2" --test=claude_command_hooks
python3 -B scripts/test.py "-qp$ref:0.2" --test=claude_command_hooks
python3 -B scripts/test.py "-qp=$ref@0" --test=claude_command_hooks
python3 -B scripts/test.py -qp "$ref:0" --test claude_command_hooks
PROTEUS_HOOK_TRACE=full python3 -B scripts/test.py --test=claude_command_hooks -vvp "$ref@0.2.0" -- stop_continues_the_same_turn_then_persists_its_success --exact
python3 -B scripts/test.py "-qp$ref@0.2.0" --test=claude_command_hooks -- --skip=-pmodel-pack@0.2.0
python3 -B scripts/test.py --test=model_exports --package="$ref@0.2.0" --locked --offline
python3 -B scripts/test.py "-p$ref@0.2.0" --test=project_check_workflow
PROTEUS_TEST_HARNESS_ROOT='' python3 -B scripts/test.py -p "$ref@0.2.0" --test claude_command_hooks --no-run
```
