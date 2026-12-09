# Proteus: какой Core проверяют Rust-модули и поставка Desktop

Контекст Dot: `88fcd7394fdc7aaa6aa672002fcd0ffddc56a51b`. Проверка только исходных манифестов, файлов блокировки зависимостей и путей их использования. Cargo, JavaScript, сборку, CI и приложение не запускали. Рабочие деревья не меняли.

**В одной поставке действительно есть две разные ревизии Rust-исходников Core.** Хост и контракты Desktop собраны из одного пина, но Rust-модули и их собственные проверки привязаны к более раннему Core. Это не доказательство поломки: полный gate Core из Desktop должен проверять часть межверсионной совместимости отдельно. У JS Hook SDK пин другой по имени, но байты совпали.

## Точные исходники

| Репозиторий | Ревизия |
|---|---|
| Desktop | `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` |
| Core | `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` |
| Modules | `6b19a3db78afaacb778c90e023cb818f0a28f121` |
| Extensions | `3b1141183d29c7ba24ef91b8a4daff7e73023c25` |

Три внешних пина совпадают с [Desktop/repositories.json](https://github.com/Proteus-harness/Proteus-desktop/blob/aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366/repositories.json). SDK Extensions локален к тому же workspace (`path = "sdk"`); это не Rust SDK модулей Core.

## Что собирает и проверяет каждый путь

| Путь | Какой Core участвует |
|---|---|
| Полный Portable Desktop | Хост Core: `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`; Desktop также линкует `proteus-contracts` из этого SHA. Сборщик запускает Modules `package.py` из выбранной ревизии; тот использует свой `cargo build --locked`, где 6 Rust-пакетов Core зафиксированы на `8b2ad89bfd2881168b308859c10cdf2757deb3cf`. |
| Gate Core, запущенный из workflow Desktop | `release.py prepare` записывает `PROTEUS_MODULES_SOURCE` в окружение; Core `scripts/test.py full` использует Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` как процессные фикстуры. Это путь новых хостов со сборкой текущих модулей на их собственном Rust-пине, а не два независимых unit-прогона. |
| Gate Modules `scripts/test.py full` | `cargo metadata --locked` находит путь Git-зависимости `proteus-core`; тестовые примеры и путь JS SDK берутся из него. Это Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`, не новый Core-хост из Desktop. `PROTEUS_MODULES_SOURCE` выбирает дерево модулей в Core, но не подменяет их Cargo.lock. |
| Standalone gate Core без override и соседнего чекаута | Базовый fallback из Core/repositories.json: Modules `f4ffd8bb20660f0a11902c4ce000d24b58cd780b`, его шесть Rust-зависимостей Core зафиксированы на `0c1b7572313230e5d123e95c722e1258a2e9ecd6`. Реальный соседний чекаут или явный override имеют приоритет. |
| Проверка самостоятельного Rust starter внутри Core gate | Независимый Cargo workspace/lock специально держит SDK `59da60a35929b6ab73550ee39c4f07f3bfa513a1`; conformance собирается из проверяемого Core. Не заменять этот пин на текущий только ради совпадения SHA. |

Источники: [Desktop release/prepare/gates](https://github.com/Proteus-harness/Proteus-desktop/blob/aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366/scripts/release.py#L48-L134), [Portable сборка модулей](https://github.com/Proteus-harness/Proteus-desktop/blob/aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366/scripts/portable.py#L112-L132), [Modules Cargo.toml](https://github.com/Proteus-harness/Proteus-modules/blob/6b19a3db78afaacb778c90e023cb818f0a28f121/Cargo.toml#L74-L80), [Modules Cargo.lock](https://github.com/Proteus-harness/Proteus-modules/blob/6b19a3db78afaacb778c90e023cb818f0a28f121/Cargo.lock#L1996-L2220), [Modules–test выбор Core](https://github.com/Proteus-harness/Proteus-modules/blob/6b19a3db78afaacb778c90e023cb818f0a28f121/scripts/test.py#L119-L150), [Core–test сборка фикстур](https://github.com/Proteus-harness/Proteus-core/blob/d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c/scripts/test.py#L185-L209), [Core–fallback](https://github.com/Proteus-harness/Proteus-core/blob/d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c/scripts/sources.py#L59-L75).

### Отличаются не только названия коммитов

| Cargo crate | Git-дерево у Modules `8b2ad89` | Git-дерево у Core-хоста `d02b36f` | Совпало |
|---|---|---|---|
| `proteus-session-semantics` | `735ef11edf49` | `735ef11edf49` | да |
| `proteus-module-sdk` | `84c219d8c6e2` | `84c219d8c6e2` | да |
| `proteus-contracts` | `d0da083d0984` | `a28ed5b831ca` | нет |
| `proteus-module-protocol` | `983dbcce792a` | `983dbcce792a` | да |
| `proteus-process-host` | `5858b2e9a05f` | `5858b2e9a05f` | да |
| `proteus-core` | `992158f153b3` | `3ff6d88655fe` | нет |

В `proteus-contracts` отличаются 3 точных пути: `src/app_protocol/transcript.rs`, `src/contracts/operation.rs`, `src/domain/events.rs`. В `proteus-core` отличаются 31 путей. Совпадение каталогов низкоуровневого протокола и SDK ещё не доказывает равенство их транзитивных контрактов. Различие Git-деревьев само по себе также не означает несовместимый сетевой или процессный протокол.

## Контроль JS Hook SDK: расхождения нет

Адаптер [sdk-pin.json](https://github.com/Proteus-harness/Proteus-modules/blob/6b19a3db78afaacb778c90e023cb818f0a28f121/hook/claude-command-hooks/sdk-pin.json) ссылается на Core `d6939cad236fe64aed6856a98f8251675636aeb3`. Portable копирует файлы из поставляемого Core, Modules gate читает файлы Core из Cargo-графа. Все пять SDK-файлов имеют одинаковые Git blob ID во всех трёх ревизиях, и SHA-256 точных байтов каждого совпадает с манифестом:

| Файл | Git blob | SHA-256 из манифеста |
|---|---|---|
| `worker.mjs` | `6c302091d3157d1c3bc601ee6179ffbc7b0d2fe9` | `731299aafcb7cf2745c1d77e0da6287b2a3a79d612df3d572e32c33b84a4d4c2` |
| `hooks.mjs` | `a9c633e04601406d0ca03cda8fac1f63b3f700a9` | `692a956bd033d69d83bf40eb855ef6cc6406b3d831db58edc44fb4de0d69c94f` |
| `ports.mjs` | `8172a94d861a32883faf1054c949a94432692247` | `bd0c2cd8ebde2421f4be474c82369a10714b6a30e09ad945d728d563ab42a543` |
| `command.mjs` | `d32710ee8debb81d8405aa7198c94bffdf66503e` | `b1448479b537280bd2f9bae060bbe7c2328e144945cd140f0a31a2857639eee9` |
| `validation.mjs` | `53becce07068f0b426046246194addf46c7b25a9` | `14dd7139012f84140edff1804c2d5325d0b0c0168471c7a3d9e221b141e4149c` |

Не ослаблять существующую проверку SHA при смене Core. Совпадение этих файлов ничего не говорит о функции запуска хуков или остальных файлах SDK.

## Что с этим делать

- Не считать зелёный Modules gate подтверждением сценария на Core из поставки. При изменении общего формата истории, схемы событий или интерфейса воркера проверять новым хостом **конкретный скомпилированный модуль с его текущим lock**. Если правка действительно требует нового контракта, совместно обновить пины и lock, затем отдельно проверить оставляемую старую пару.
- В обзорах/отчётах различать SHA хоста, Cargo-пин модулей и хеши JS SDK. Запись `sources` описывает рабочие деревья компонентов; в частичной сборке `module_sdk_source` относится к копируемому JS SDK, а не к Rust-пину. Не выдавать один хеш за происхождение всех бинарников.
- Самостоятельные проверки Core и starter полезны как отдельные сценарии. Не переносить пины и не добавлять сквозные проверки по одному лишь отличию SHA. Этот отчёт не нашёл подтверждённого сломанного интерфейса.
