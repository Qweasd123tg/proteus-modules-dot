# Wave 91 — Core: четыре кандидата на высвобождение владельца

Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, Dot `ef2b418aac0a079325b037087bbd21316c78da89`. Ни компиляции, ни новых патчей/тестов. `matrix.json`: семь текущих Git blobs/SHA-256 и 38 строгих apply/reverse-последовательностей на базе и после готовой очереди; режимы и байты возвращаются. Все 30 ready blobs сверены заново по этому Dot. У семи файлов патчей 11 меняемых путей, единственное пересечение — рабочий и тестовый watcher в `profile_watch.rs`, проверены оба порядка. С +30 общих файлов нет.

| Комбинация | Upstream thin | Core +30 thin |
|---|---|---|
| Три диагностических патча (A) | `df370da68b5b2c2559988700194f902bd3a6efa4` | `f5bc8b388d5b66f3cd0c766ef2f9edde23fa32fd` |
| A + /addons, watcher, quota (B) | `dcab354e0827369252b6b21031773b9de1dd698c` | `b1cdf73f3295f70b7bc10ca75be7821717ea89ed` |
| B + workspace GET (только source) | `9fcad15786c612ba8e4ff35ad9a917907562777e` | `2488f1306d82c4cecbe49e6eaad06f578f042148` |

## Порядок допуска

1. **Watcher и quota.** Один Core libtest ELF на A и один на B, одни и те же Cargo.lock и профиль. Четыре адресных теста, без модели, воркеров и SQLite/JSONL. В A два теста владения должны упасть именно на удержанной старой ссылке; debounce и приоритет ошибки должны пройти в A и B. В B должны пройти все четыре.
   - `app_server::profile_watch::tests::dropped_session_is_not_owned_by_pending_profile_observation`
   - `app_server::profile_watch::tests::controlled_profile_observation_keeps_error_and_recovery_debounced`
   - `core::runtime::tests::model_quota::quota_lookup_releases_unrelated_snapshot_before_provider_returns`
   - `core::runtime::tests::model_quota::quota_lookup_preserves_provider_error_and_epoch_result`
2. **/addons**, те же ELFs, ещё по одному фильтру `app_server::http::tests::addons::pending_addons_catalog_does_not_retain_unrelated_profile_generation`. В A старый snapshot удерживается после фактической смены профиля; в B старый provider ещё отвечает, а ненужный старый snapshot уже удалён. Нужен только локальный Python3 и репозиторный stdlib component fixture; не использовать тест со штатной Reference/JSONL или реальными инструментами. Gate уже отдельно проходил 3/3 на Python, но это не доказательство Arc/drop Core.
3. **Workspace GET оставить кандидатом.** Совпадение 11 маршрутных веток и строгая совместимость установлены без Rust. Опубликован только план `reports/wave90-workspace-admission-gate.md`, а не Rust-регрессия: будущий барьер на одном ordinary file, после shutdown допущенный GET отвечает тем же workspace, повторный запрос получает штатный отказ, Weak свободен до release. Узкой fixture понадобится адресуемый JSONL draft; не добавлять её в первый A/B и не подменять новым Git/поисковым прогоном.

**Что реально блокирует сборку:** (1) закреплённые `rustc`/Cargo **1.95.0** здесь отсутствуют (даже `rustup`, стандартный toolchain path отсутствуют); (2) нет подготовленных offline crate registry/source для исходного Cargo.lock в проверенных местах, `CARGO_HOME` не задан. Следовательно, конкретную отсутствующую crate утверждать нельзя. Нужны полный точный исходный Core workspace с локальными path crates и восстановленный source cache; C linker, Python и место здесь есть. После восстановления — один прямой `cargo test --locked --offline -p proteus-core --lib --no-run` на A/B, затем точный фильтр на полученном executable, не полный runner модульных фикстур. Оба дерева в таблице — **только проверенный поднабор**, не очередная сборка полного Core. Ошибка линковки, таймаут fixture и 0 тестов не считаются RED. Из дешёвой изоляции можно заключить лишь совместимость источников, паритет формы/веток и живучесть Python gate; Rust lifetime/Send и нативные RED/GREEN ещё открыты.
