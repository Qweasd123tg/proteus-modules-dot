# P0 · Версии и потребители перед переездом

Это снимок входных контрактов, а не обещание их взаимозаменяемости. Эксперимент #1926 не изменяет ни один из этих форматов.

| Репозиторий | Ревизия исходников | SHA-256 корневого Cargo.lock |
|---|---|---|
| Proteus-core | `339d1582ac9b197b5c83e000545daf628b0e1bef` | `4a1bbdfd2f0746cb0a6bf2088c6a11f9cff5f3800181f5ae073d62cfea8784b5` |
| Proteus-modules | `d6375caeeb948e7da9d495f2fe224e7d500ad25c` | `30e8a7054432502fe129b293159d44a6ac5bc9a0034107bd626e8d66d9ade2aa` |
| Proteus-desktop | `96a2f0cd43d85a1d9b368acd0992e7ebd1861cac` | `2ebc339847d9d307d5db63138a5e3e238a906af3e753034b4564a93c537f340f` |
| Proteus-desktop-extensions | `c21fb7d68a1240c49b362f664eca7cd6dbf83619` | `de63fdc3ddc145f784b28aaaa8dff75b6e5e94398b21f2dc200cf76e3ba09169` |

Различаются три набора версий:

- `Proteus-desktop/repositories.json` закрепляет runtime Core, Modules, Extensions ровно на трёх ревизиях из этой таблицы. `Proteus-core/repositories.json` отдельно закрепляет Modules `f4ffd8bb20660f0a11902c4ce000d24b58cd780b`. Не заменять эти две проверки одним поиском актуального main.
- `Desktop/Cargo.lock` закрепляет `proteus-contracts` на `5f47abc619b0086c0a09ab52d82eb2e65f59977a`. `Modules/Cargo.lock` закрепляет Core и ещё пять библиотек оттуда на `63f8571997f0b1525826fe1223a58b457f1d8218`. Совместимость Rust DTO/SDK и совместимость упакованных процессов проверяются отдельно.
- Публичные версии протокола, версии предметных контрактов и форматы данных не следуют из номера сборки. Механическое извлечение crate само по себе не даёт оснований их повышать.

| Граница | Что зафиксировано на исходном срезе | Потребители и шлюз |
|---|---|---|
| Запуск process module | component protocol `v3`; exact export identity, обязательные features, lifecycle и broker authority. Источник: Core `crates/proteus-contracts/src/contracts/process_module.rs`, `crates/proteus-module-protocol/src/{binding,authority,v3/*}.rs`. | Host Core и process conformance, Rust SDK и скриптовые workers. PR-02 проверяет тот же handshake/wire, обязательные features, маршрутизацию, отмену и ошибки; не открывает служебные операции гостю. |
| Предметные process contracts | tool `v7`, policy `v2`, context `v3`, context provider `v4`, model `v14`, hook `v8`, workflow `v23`, session storage `v2`. Источники: `contracts/{process_slots,process_model,hook,workflow,session_storage}.rs`. | SDK typed clients, Modules, Core и примеры `examples/modules/{rust-tool,hook-process,context-preparation-process}`. PR-02 сравнивает старые exact descriptors; PR-06..08 переводят families с обновлением обеих сторон. |
| Публичное приложение | Текущие HTTP/SSE и ACP остаются по своим маршрутам и формам, без нового общего номера «Application API» в P0. Conversation view schema **1**: `contracts/conversation/view.rs`. AgentControl schema **1**: `contracts/agent_control.rs`. | Desktop / CLI / внешний ACP-клиент. PR-11 проверяет старые send/steer/resume, PR-17 transport parity; не переносит ownership чата в Desktop. |
| UI extensions | Manifest и JSONL stdin/stdout **protocol 4**; согласование дополнительных возможностей отдельно. Источник: Extensions `PROTOCOL.md`, клиентские fixtures Desktop. | Desktop, каждый расширяемый renderer и SDK. PR-18 сохраняет примитивы, fallback, ACK, порядок и native lifecycle; PR-19 пакет не отменяет раздельные права UI/backend. |
| Профили и assembly | `AssemblyPlan` schema **4**; `ConfigSnapshot` schema **8**. Источники: `core/assembly/types.rs`, `core/config_snapshot.rs`; текущие профили `tests/config_profiles.rs`. | CLI, Core, Desktop inspection и поставка. PR-03 тестирует закрепление epoch и смену сборки, PR-19 install/upgrade. Не выдавать эти номера за версию произвольного файла профиля. |
| Данные | Journal schema **21**, метаданные Session Storage **4**. Источники: Core `storage/journal.rs`, Modules `storage/session-storage/src/identity.rs`. | Modules JSONL/SQLite, Core validation/recovery, Desktop через backend. Новый самостоятельный namespace возможен с PR-04; старый conversation writer не меняется до согласованного PR-11. PR-10 конвертирует копию и валидирует ссылки, schema и историю. |

Служебная сборочная оснастка, debug fixtures и тесты меняют версии только явно. Никаких реальных ключей, домашних журналов или запросов к платным моделям в corpus. Если версия расходится с зафиксированной, фиксируем точный producer–consumer и проверяем их вместе, а не выравниваем SHA в надежде на совместимость.
