### Memory Adapter: определения инструментов без экземпляра хранилища

В `context_provider/memory-adapter/src/tools.rs` описание `remember_fact` и `recall_memory` вынесено из generic-реализации `MemoryTool<S>` в одну закрытую функцию, которая строит `ToolSpec` без `MemoryStore`. Действующий `spec_json()` использует её же. Это разделение ответственности, а не изменение запуска или схемы инструментов: хранилище нужно для вызова, но не для построения дескриптора.

**Основа.** Modules `34051698018278e1601defaf248d81fecbdf92c1`, Dot `768c30430e4b5a42fad597ec1fd19ff6af35f929`. Сначала применить **#0282** (SHA‑256 `31b5556c62dac4896ed9f2fc9236165aa99085e705adb947d2335c624a302fb7`), затем этот патч (SHA‑256 `a53aecacc3f6020cf7206b229fe113a578361fef4d4fbb93436878514736080c`, байты кандидата W82 не менялись). После #0282 и после нового патча blob `tools.rs` соответственно `d33d3e0de024b5c77b9ea08414e821f7764cfcbf` и `c96b2fa9ee86f1fbb7a60cd7534a116a2f08e1c2`. На голом upstream новый патч не применяется. Прямое и обратное применение обоих слоёв, `git diff --check` и rustfmt 1.95.0 целевого файла прошли.

**Нативный A/B.** Linux x86_64, Rust/Cargo 1.95.0, неизменный Git blob `Cargo.lock` `f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2`; contracts закреплён на Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`. В обе версии добавлена одинаковая временная проверка (SHA‑256 `13d55768423ad5152843e697c50adcd719291cefe3a65251c353dd98a08274b6`). **5/5** на #0282 (4 штатных + временная) → **6/6** с W82 (те же + новый штатный регрессионный тест). Временному тесту подходит только хранилище в памяти, попытка записи вызывает ошибку теста. Дескрипторы обоих инструментов совпали байт в байт до/после (`spec_json` и сериализованный `ProcessToolDefinition`), чтений при построении дескрипторов нет. Через обычный вызов адаптера `invoke_json` проверена передача лимитов в хранилище: не задан → **20**, явные **0** и **3** не подменяются; wire-ответы совпали. SHA‑256 двух строк witness на обеих сторонах `f5e1a0fe559eaf76637953a43c04a0e409d51c241f8a9efc52e897b70cc3d532`.

| SHA | #0282 | #0282 + W82 |
|---|---|---|
| Git tree без временного теста | `d45fc5e7e3a9d8c8875ca520a45cf57a0dc0e290` | `6af1f107d8055130a4ef5504ec1dd8075f4510ca` |
| Git tree с временным тестом | `5fcff7ad26d7a95ba3cb4a0f45142d71e78431be` | `6f3c462c7da10c3aceae9d4d86e00152f8c381dd` |
| SHA‑256 libtest на стенде | `da654f77ce6ca5ddea6f9a0832aeee0b0aab6d10b8c8593d19d9e13231ff97c7` | `f315e243e77dfb3cf3a21b2ef62bbbe1bcf47e52f170c8ed942586634ff1f293` |

Воспроизведение: поверх каждого слоя добавить в конец `tools.rs` пустую строку и [временный Rust-тест](../diagnostics/memory-tool-schema-recall-parity.inc.rs). Выполнить `CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0 cargo +1.95.0 test --frozen -j2 -p memory-adapter --lib -- --test-threads=1`. Для сравнения JSON отдельно запустить тот же libtest с фильтром `--exact tools::wave94_diagnostic::process_schema_and_runtime_recall_keep_same_limit_contract --nocapture`, затем сравнить только строки `tool_definition_wire=` и `recall_result_wire=`.

**Не меняется.** SQLite worker по-прежнему открывает БД в `context_provider/sqlite-memory/src/lib.rs::register_modules`, до регистрации tools и context provider. Протокол удалённого обнаружения и правила запуска воркеров не менялись. Проверен адаптер, не RPC/Portable; ускорение, ОЗУ и число запусков процессов не измерялись.
