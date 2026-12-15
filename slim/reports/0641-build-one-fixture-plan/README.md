# ARCH141 · Modules · Один план подготовки тестов

В `scripts/test.py` классификатор возвращал пакеты, признак широкого выбора и строковый режим. Затем `main` заново решал, нужны ли Core, бинарники, установщики и Node. Теперь `required_fixtures` сразу возвращает нужные ключи окружения. Например, для точного `claude_command_hooks` это корень Core и SDK хуков; для `project_check_workflow` только корень Core. Список всех четырёх ключей служит и для проверки явных переопределений. При добавлении цели со знакомым набором зависимостей достаточно одной записи в таблице.

**Масштаб:** один скрипт, +48/−48 строк (6 639 → 6 202 байта). `main` сократился с 59 до 44 строк. Вместо трёх мест вызова `cargo test` осталось одно. Каждая успешная команда, как и прежде, вызывает его один раз. Это изменение ответственности, не ускорение тестов. Код приложения, сами тесты, модули и публичные интерфейсы не менялись.

**База:** `Proteus-harness/Proteus-modules@f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`, затем #0474 → #0522 → #0616 → #0620 → #0630 → #0633 из `Qweasd123tg/proteus-modules-dot@e85e923b06976c4c21b362ba17b3cde137471777`. Core из Cargo.lock: `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`. Патч SHA-256 `ffcaabcf144fd8fa393d0ee6552d9c5c9b46a430dfb6194022f27090b1b778a4`. Строгое применение и отмена: `b16f7a5c87112b88727b85fd2c76ebcc6628eea1` → `3b2d0a9ea1da69b40a6d17b2e4289d221257b2dc` → исходное дерево.

## Проверки до и после

* Штатный runner, Linux x86_64, Rust 1.100.1 и Node 24.24.0. Внешние зависимости Cargo взяты из кэша, цели workspace собраны заново для исходной стороны, затем в том же каталоге заменён только скрипт. Claude: 33/33 Node и 3/3 Rust; `model_exports` 5/5; `project_check_workflow` 3/3. Отдельно точный Stop с полной трассой: 33/33 Node и 1/1 Rust, 2 отфильтрованы. С `--no-run` и пустым переопределением создана тестовая программа без исполнения. SHA-256 пяти бинарников совпали. У этих команд не появлялись ни `dist`, ни два посторонних `node_modules`, ни отдельный session-storage.
* Python 3.12.16 и 3.13.5: **16/16** штатных тестов маршрутизации с каждой стороны, 140 обращений к runner на 137 уникальных парах «аргументы + окружение». Набор обнаружил 16/16 искусственных нарушений логики.
* На каждой версии Python с имитацией дочерних процессов: 228 312 пар одинаковых трасс (аргументы, порядок, рабочий каталог, окружение на момент вызова, код возврата Cargo 101). В том числе все 81 сочетание отсутствующих, пустых и заданных ключей подготовки на 40 командах при трёх вариантах `CARGO_BUILD_TARGET`. В 15 сценариях проверены также код 0 и 167 отказов: неуспех или отсутствие исполняемого файла, повреждённый JSON и нехватка полей. При отказах совпали шаг остановки и ошибка.
* Реальная негативная проверка в двух копиях: вместо каталога `CARGO_TARGET_DIR` задан обычный файл. В 16 парах совпала команда `cargo build` перед ожидаемым отказом; дальше выполнение не шло. В 14 случаях выбраны все 22 бинарника (включая `full`, `full --no-run`, `codex_model_resume`, смешанную и неизвестную цели, по два значения каждого ключа для Claude). В двух случаях `model-pack` выбрал только session-storage. Это проверка маршрутизации и остановки, не успешная сборка всех модулей.
* **Успешная полная подготовка с пустым переопределением:** официальный runner, точный фильтр Stop, `PROTEUS_HOOK_SDK_ROOT=''` и полная трасса. Проверены хеши всех 22 бинарников из индекса, совпадают между вариантами. Две установки npm (123 и 395 пакетов), 53 успешных Python-теста + 1 штатный пропуск (нужны отдельный Core и две версии sqlite-memory), 33/33 Node и 1/1 Rust. На Python 3.12.16 и 3.13.5 отдельно подтверждён тот же результат общего набора Python. Команда `full` до завершения всех тестов Rust workspace не запускалась.

## Отдельная находка, не исправлена в этом патче

Cargo 1.100.1 принимает `-qpproteus-reference-module`, `-qp=proteus-reference-module` и `-p=proteus-reference-module`. С `--test=claude_command_hooks` на каждой из этих трёх форм до и после проходят 3/3 Rust, **но 33 теста Node не запускаются**. Обычный `-p proteus-reference-module` выполняет оба набора. Это расхождение в разборе коротких ключей, не падение тестов Claude. Исправление требует отдельного изменения поведения, в том числе проверки смешанных пакетов, аргументов после `--` и переопределений.

## Повторить из корня Modules до и после

С заполненными кэшами Cargo и npm; для чистой машины разрешить установку закреплённых зависимостей.

```bash
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
export CARGO_BUILD_JOBS=2 CARGO_NET_OFFLINE=true RUSTFLAGS=''
unset PROTEUS_TEST_HARNESS_ROOT PROTEUS_TEST_MODULE_ARTIFACTS
unset PROTEUS_HOOK_SDK_ROOT PROTEUS_TEST_SESSION_STORAGE_MODULE PROTEUS_HOOK_TRACE
python3 -B -m unittest discover -s tests -p test_runner_fixtures.py
python3 -B scripts/test.py -p proteus-reference-module --test claude_command_hooks
python3 -B scripts/test.py --test=model_exports --package=proteus-reference-module --locked --offline
python3 -B scripts/test.py -pproteus-reference-module --test=project_check_workflow
PROTEUS_HOOK_TRACE=full python3 -B scripts/test.py --test=claude_command_hooks -p proteus-reference-module -- stop_continues_the_same_turn_then_persists_its_success --exact
PROTEUS_TEST_HARNESS_ROOT='' python3 -B scripts/test.py -p proteus-reference-module --test claude_command_hooks --no-run
for sel in -qpproteus-reference-module -qp=proteus-reference-module -p=proteus-reference-module; do
  python3 -B scripts/test.py "$sel" --test=claude_command_hooks
done
PROTEUS_HOOK_SDK_ROOT='' PROTEUS_HOOK_TRACE=full npm_config_offline=true python3 -B scripts/test.py -p proteus-reference-module --test claude_command_hooks -- stop_continues_the_same_turn_then_persists_its_success --exact
python3 -B -m unittest discover -s tests -p "test_*.py"
```
