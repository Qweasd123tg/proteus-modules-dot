# Proteus: снижение связности

Независимый пакет поверх трёх исходных репозиториев, не часть переезда P5–P9. Ничего не применять пачкой к этому репозиторию.

| Файл | Исходный репозиторий / точная база | Проверка |
|---|---|---|
| [Выбор модели при сбое каталога](ready/0001-model-catalog-degradation.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Оба новых теста падали до патча, после 23/23 на сокращённом нативном стенде без SDK HTTP, с локальными версиями зависимостей. Не полный `--locked` и не Desktop. |
| [Каталог OpenCode Go при подготовке запроса](ready/0002-go-catalog-request-order.patch) | Modules `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e`; Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf` | До патча 0/1, после 1/1 на точных исходниках с исходным Cargo.lock, без запроса к провайдеру. |
| [Один снимок настроек модели](ready/0003-core-settings-snapshot.patch) | Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`; рабочие модули `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e` | До патча сценарий терял настройку при одновременной смене провайдера; после прошли 17/17 нативных тестов AppServer session_model с настоящим JSONL-воркером и тестовой моделью, без GUI и Portable. |
| [Обновление списка Files независимо от Git](candidates/files-refresh-while-git-pending.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Форматирование и применимость, без нативного прогона. |
| [Диагностика готовности HTTP и перерисовки](diagnostics/sdk-http-completion-regression.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Диагностический тест, не исправление. Применимость и разбор Rust, без нативного прогона и без проверки реального stdio-цикла. |

Готовые патчи независимы. В соответствующей чистой рабочей копии: `git apply --check <patch>`, затем `git apply <patch>`. Для проверки: `cargo test --locked -p extension-model` или `cargo test --locked -p model-pack --lib adapters::openai::go::tests::existing_worker_can_encode_a_discovered_model_before_describe -- --exact`. Папки candidates и diagnostics не входят в набор для интеграции.

Ещё один подтверждённый по исходникам стык Desktop `b90e4993591c63930283762c6cd288549ffa02d7`: рантайм виджетов принимает неиспользуемый Window; кроме того, вложенная страница любого попапа определяется по Picker с действием «назад». Первый случай простой, второй требует теста совместимости существующего выбора модели; патчей на него здесь нет.
