# Modules: не готовить runtime-фикстуры, когда пакет только компилируется

База: `Proteus-harness/Proteus-modules@f7e3f0b3b656a3a70816d06605504eb021b2f8bd`.

Для явно выбранного пакета `python3 scripts/test.py -p PACKAGE --no-run` делегирует компиляцию Cargo, не подготавливая окружение для запуска. У rg-search исключён повторный вызов Cargo metadata; у model-pack также не собирается внешний процесс хранения, а у reference не запускаются пакетирование и посторонние npm/Python/Node-проверки. Удалены не проверки, а вызов их подготовки в режиме без исполнения. Переменные этих фикстур не используются в compile-time `env!` / `option_env!` текущих реализаций. Обычные запуски, full (включая full --no-run), широкий или неоднозначный выбор пакетов, фильтры после `--` не меняются.

На Linux с Rust 1.95.0, одинаковым тёплым target и offline Cargo, 6+6 чередующихся запусков `python3 scripts/test.py -p rg-search --lib --offline --no-run`: медиана времени всей команды **622 → 204 мс**. Начальная пересборка исключена. SHA-256 тестового бинарника совпал во всех запусках (`bbbcc1b8b3f994e696ccc9843044cb99bf57237724f7834b4b88e2e8a53b7307`). Это не ускорение rustc или всей поставки.

Проверки: 6 unit-тестов Python runner; обычный родной Linux-запуск `python3 scripts/test.py -p rg-search --lib --offline`: 13 passed, 1 ранее помеченный ignored benchmark. Для model-pack и reference подтверждён выбор команд в тестах Python; полная нативная сборка этих целей не измерялась. Hosted CI, full и Portable не запускались.

Применение: git am 0001-modules-skip-runtime-fixtures-for-compile-only.patch
База: f7e3f0b3b656a3a70816d06605504eb021b2f8bd
Коммит: df754fa1d7b8cb12ba21353f8076adae8b0f8329
Дерево: b960a015a72b7e259cf13e0dd8df0b2ece4f10b9
