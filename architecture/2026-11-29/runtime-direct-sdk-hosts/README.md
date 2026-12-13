# Modules: runtime использует host bridge напрямую из SDK

База: `Proteus-harness/Proteus-modules@b476a8cca8f0906455753014622d8fbdc08e7899`.
Проверка и применение: `git apply --check --whitespace=error modules.patch && git apply modules.patch`.

Раньше `exports.rs` обращался к локальному приватному `hosts.rs`, который только переэкспортировал через `*` имена из Core SDK. Теперь потребитель явно импортирует из SDK шесть используемых адаптеров. Файл-прослойка удалён целиком. Типы адаптеров, правила доступа, маршрутизация, разрешённые callback-методы и версии IPC сохранены; это чистка дерева исходников без заявленного выигрыша в CPU/ОЗУ.

Проверено: 11 тестов runtime, 5 сценариев model exports (включая реальный IPC). Собраны поставляемые model-pack и SQLite memory; все 9 проверенных ответов старого и нового SQLite workers совпадают.
