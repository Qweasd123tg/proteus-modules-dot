# ARCH140 · Modules · Проверка Claude hooks без сборки других адаптеров

**Результат:** на этом Linux-стенде повторный запуск одной команды разработки занял **26,85 → 5,77 с** по медиане трёх пар (−78,5%). Все 33 проверки Node и 3 проверки Rust остались на месте. Время запуска самого агента, FPS и память приложения не измерялись.

## Что меняется

Точный выбор `-p proteus-reference-module --test claude_command_hooks` запускает три этапа вместо семи: `cargo metadata --locked`, все четыре файла `node --test` и исходный `cargo test`. Он больше не собирает 22 самостоятельных модуля через `package.py`, не делает два `npm ci` для Pi Tools и OpenCode и не запускает общие Python-тесты установки. Это независимые задачи полной интеграции. Код самого хука не менялся.

* Rust получает `PROTEUS_TEST_HARNESS_ROOT` из ревизии Core в Cargo.lock. Нужны реальный Node-воркер, Python для `project_check_tools.py` и физический JSONL через `CARGO_BIN_EXE_proteus-reference-module`. Отдельный бинарник session-storage не используется.
* Node получает `PROTEUS_HOOK_SDK_ROOT` из той же ревизии. Ошибка Node останавливает выполнение до Rust. Проверки запрета записи, подтверждения хостом после преобразования аргументов и продолжения хода после Stop не отключаются.
* `full`, выбор пакета целиком, несколько целей, шаблоны, неизвестные флаги и `codex_model_resume` оставлены на прежнем пути. Для запускаемых тестов Claude явное наличие любой из четырёх переменных, даже с пустой строкой, возвращает полную подготовку: `PROTEUS_TEST_HARNESS_ROOT`, `PROTEUS_HOOK_SDK_ROOT`, `PROTEUS_TEST_MODULE_ARTIFACTS`, `PROTEUS_TEST_SESSION_STORAGE_MODULE`. Правила `--no-run` не менялись. `PROTEUS_HOOK_TRACE=full` задаёт глубину трассы, а не выбор пакетов.
* Изменения: `scripts/test.py` +4/−3, `tests/test_runner_fixtures.py` +18/−7. Всего +12 строк для разграничения подготовки и её проверки, код продукта ±0.

## База и проверка применимости

* Proteus-harness/Proteus-modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`. Последовательно применить файлы #0474 → #0522 → #0616 → #0620 → #0630 из `slim/ready` Dot на `1408608cf259653025378eee167ea56a250e9bb3`, затем этот патч. Закреплённый Core `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`.
* SHA-256 патча: `d8e3308d2b36438b2e9471b8f89538ceeadd5505b930a8a46d57835b197e95c6`.
* Деревья до → после → после отмены: `4d73b789607dac8bc8d450c07877d0d0eaa483ae` → `b16f7a5c87112b88727b85fd2c76ebcc6628eea1` → `4d73b789607dac8bc8d450c07877d0d0eaa483ae`.

## Что проверено

1. Два отдельных рабочих дерева с прогретыми внешними зависимостями Cargo, но без собранных целей workspace. В обычном режиме и с `PROTEUS_HOOK_TRACE=full` до и после прошли 33/33 Node (0 пропусков) и 3/3 Rust. В обоих режимах один ход, два вызова Stop; в журнале соответственно попытки [0] и [0, 1]. В дереве после не было ни до, ни после запуска `dist`, обоих чужих `node_modules` и отдельного session-storage. Также проверен точный фильтр Stop: 33/33 Node, 1/1 Rust (2 отфильтрованы).
2. Шесть тёплых запусков стандартной команды в одном каталоге с чередованием патча AB, BA, AB. Без перекомпиляции, с неизменными SHA-256 reference и тестового бинарника. Во всех 33/33 Node и 3/3 Rust. Время всей команды, секунды:

   | Пара | До | После |
   |---|---:|---:|
   | AB | 26,849 | 5,769 |
   | BA | 25,566 | 5,452 |
   | AB | 27,457 | 7,720 |

3. Контроль на патче с пустым `PROTEUS_HOOK_SDK_ROOT`, полной трассой и фильтром Stop: повторно проверены SHA всех 22 бинарников, установлены 123 и 395 npm-пакетов, запущены 54 Python-теста (53 прошли, 1 пропущен), 33/33 Node, 1/1 Rust. Отрицательные пробы на отдельной копии: повреждённый Cargo.lock останавливает запуск до Node; дополнительный падающий Node-тест (33 успешных и 1 ошибка) прерывает запуск до Rust.
4. На Python 3.12.16 и 3.13.5 до и после: 16/16 тестов маршрутизации; 127 → 137 различных комбинаций без потерь; 11/11 намеренных поломок обнаружены. Общий набор Python: 53 прошли, 1 штатно пропущен в обоих вариантах (перенос между двумя версиями sqlite-memory требует отдельного Core и двух воркеров).
5. Имитация команд и окружения на каждой версии Python: 218 669 сравнений, из них 218 285 идентичны. Ровно 384 ожидаемых изменения только у точной цели Claude без явных переопределений. Сохранились аргументы Cargo, пути Core и SDK, флаги и возврат кода 101. Это не 218 669 нативных запусков.

## Повторить

Linux, Rust 1.100.1, Node 24.24.0, npm 11.21.3, Cargo и npm с заполненными офлайн-кэшами. Внешние зависимости были предварительно собраны; цифры не относятся к сборке с пустым кэшем. Из корня Modules до и после патча:

```bash
unset PROTEUS_TEST_HARNESS_ROOT PROTEUS_HOOK_SDK_ROOT PROTEUS_TEST_MODULE_ARTIFACTS PROTEUS_TEST_SESSION_STORAGE_MODULE PROTEUS_HOOK_TRACE
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 RUSTFLAGS=''
export CARGO_NET_OFFLINE=true npm_config_offline=true
python3 -B -m unittest discover -s tests -p 'test_runner_fixtures.py'
time python3 scripts/test.py -p proteus-reference-module --test claude_command_hooks
PROTEUS_HOOK_TRACE=full python3 scripts/test.py -p proteus-reference-module --test claude_command_hooks
PROTEUS_HOOK_SDK_ROOT='' PROTEUS_HOOK_TRACE=full python3 scripts/test.py -p proteus-reference-module --test claude_command_hooks -- stop_continues_the_same_turn_then_persists_its_success --exact
```

Полный `scripts/test.py full` для всего workspace не запускался. Модели, графический интерфейс и Portable не тестировались. Рост скорости связан с отсутствием посторонней подготовки, а не с ускорением самих хуков.
