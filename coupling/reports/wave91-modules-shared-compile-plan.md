# Wave 91: один нативный рубеж для двух кандидатов Modules

**Сейчас:** нативная проверка заблокирована. На стенде нет `rustc`, `cargo`, `rustup` и пользовательского Cargo-кэша в стандартных местах. Временные точные деревья из W87/W90 неполные; это не workspace для Cargo. Ничего не устанавливал, не скачивал, не запускал CI и не менял исходники. Привязка работы: Modules `34051698018278e1601defaf248d81fecbdf92c1`, Dot `ef2b418aac0a079325b037087bbd21316c78da89`; свежий Dot без сети не перечитывал, опираюсь на байты кандидатов, привязанные предыдущими exact receipts.

## Что ставить в очередь

1. **Первым OpenAI Responses (W89/W90).** Патч `modules-openai-share-stream-text-position.patch`, SHA‑256 `b058ee684a372e7ad48c9d8e313f2f09e7ebdf9a02069f7ce6521c3ac7199817`. Это обычная ветка SSE (`openai.rs:331,345`), а не только восстановление. `-p model-pack --lib`.
2. **В ту же сборку FileRef (W87/W88), только если первый тест не задерживает:** `modules-codex-count-file-ref-text-without-copy.patch`, SHA‑256 `61b91ca961f4f6715ec789bd98495f098ba9af4966d070bbcddc58cbf220843d`. `-p codex-context-preparation --lib`. Независимые файлы, без общих хэнков, manifest или lock. Обычный Codex передаёт готовую оценку, выигрыш относится к запасной оценке входа и подсчёту после локальной замены (W88), не к каждому ходу.
3. **SQLite не нужен для этого рубежа.** W82 — чистый `-p memory-adapter --lib typed_definitions_do_not_need_a_memory_store`; пакет зависит только от `proteus-contracts` и `serde_json`. Подготовка требует #0282 изменить базу `tools.rs` (0b227495 → d33d3e0d), затем W82 `a53aecacc3f6020cf7206b229fe113a578361fef4d4fbb93436878514736080c`; #0201 совместим, но не необходим. Поскольку это отдельная последовательность, не увеличивать основной gate ради неё. Даже её зелёный unit ничего не доказывает о запуске SQLite worker без создания базы.

## Что должно уже быть на выбранном стенде

- Полный чистый чек-аут точного Modules; `rust-toolchain.toml` blob `c1d5d58517806297e55b78b0fb7266a5ec263fbb` задаёт Rust **1.95.0** (а не версию Desktop); `Cargo.lock` blob `f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2`. Сверка Rust/Cargo, target и входных SHA перед запуском. Не использовать новый Core `main` вместо закреплённого.
- У обоих пакетов Git-зависимость `proteus-contracts`; тесты `model-pack` дополнительно объявляют `proteus-core` как dev-dependency. Для locked checkout нужен git-источник Proteus-core на `8b2ad89bfd2881168b308859c10cdf2757deb3cf` и точные транзитивные registry/Git-артефакты из Modules lock в доступном Cargo home. Простой sibling checkout Core недостаточен без предусмотренной Cargo доступности источника; не подменять source или редактировать lock, чтобы получить зелёный результат.
- `model-pack` всё равно компилирует production-зависимости `eventsource-stream`, `reqwest` 0.12 (json/rustls-tls/stream), `ring`, async/Tokio/futures, serde, а также `rusqlite = 0.41.0` с `bundled,cache`, хотя конкретный тест не трогает БД. Нужны уже доступные C toolchain/линкер для `ring` и bundled SQLite. Нельзя обещать, что «только один тест» не затронет Core и эти зависимости при сборке. `codex-context-preparation` напрямую требует только contracts, `rand` 0.9 и `serde_json`; он не требует `model-pack`/Core dev графа. Полный список разрешённых версий определяет lock; следующее отсутствие после Rust пока не локализовано попыткой сборки.

## Единственная совместная проверка, когда это уже доступно

В отдельном точном рабочем дереве применить только два известных кандидата; сохранить цифры до/после (SHA исходников, три затронутых файла, toolchain, lock), не смешивать со всем накопленным стеком. Имена тестов снимать из конкретного двоичного `--list`, не брать последний файл из `target/` наугад.

```sh
cargo test --frozen -p model-pack -p codex-context-preparation --lib --no-run -j2 --message-format=json
```

Один dev `CARGO_TARGET_DIR`, ограниченная параллельность. `--frozen` фиксирует lock и запрещает сетевое заполнение; при отсутствии кэша остановиться, ничего не догружать. Сам `--frozen` не песочница для build scripts: сохранить сетевые ограничения стенда. Из JSON текущей команды принять только соответствующие `compiler-artifact` с нужными package_id, `target.kind=["lib"]`, `profile.test=true`, `executable`; выполнить на этих двух harness по `--exact`, списком ниже. Ни интеграционный `cargo test --workspace`, ни запуск mock-provider HTTP, ни реальный SDK/модель не нужны.

| Пакет | Минимальные unit-фильтры |
|---|---|
| model-pack | `phase_updates_preserve_last_visible_part_and_empty_deltas_do_not_move_it`; `repeated_terminal_repair_keeps_stream_state_and_ordered_parts`; `refusal_delta_done_and_terminal_preserve_visible_text_and_metadata`; `authoritative_terminal_or_completed_items_do_not_build_streamed_items` |
| codex-context-preparation | `file_reference_count_preserves_empty_absent_and_utf8_bodies`; `file_reference_count_uses_unix_path_display` или `file_reference_count_uses_windows_path_display` на соответствующем target; контроль `compacts_at_the_threshold` с уже имеющимся TestHost (никакой реальной модели) |

Если общего стенда нет, но contracts + context deps доступны, провести этот же, более лёгкий, gate только для context **без** заявления о модели. Если есть production deps model-pack, но нет точного Core dev-графа, `cargo check --frozen -p model-pack --lib` полезен лишь как частичный compile-check, статус candidate/test-needed сохраняется. Если даже этого нет, не гонять ещё раз Python-аналоги обеих волн.

Извлечённые `HashMap`/`fmt::Write` могут проверить арифметику индекса и байтов, но не Cargo-compatible `MessagePhase` и `ContentPart`, реальные JSON/UUID и выбор terminal repair; такую компиляцию нельзя считать заменой текущему нативному рубежу. Зелёный рубеж также не доказывает выигрыш по времени или PSS.

Локальные первичные входы: W90 `model/model-pack/Cargo.toml` blob `c7eebf66d13d0b892b3e8fab8047c06083e9e853`, W88 `hook/codex-context-preparation/Cargo.toml` blob `b506cfcc0b41de44175a5bfc5e25764e943f7095`, W82 `context_provider/memory-adapter/Cargo.toml`; W71 точное дерево/запись о toolchain, W88/W90 результаты проверки публикаций.
