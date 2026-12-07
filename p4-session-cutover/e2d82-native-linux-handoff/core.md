# Core/Modules для синтетического прогона P4

**Нужна точная отладочная пара, не обычный Portable и не произвольный `main`.**
В Git опубликованы патчи, квитанции и результаты, но не готовые ELF. Текущий пакет передачи не содержит проверенного E77 Core ELF/`.zst`: временный бинарник был удалён после предыдущего доказательного прогона. Старый E66 Core не поддерживает нужный однократный ход.

### Исходники и контрольные точки Core

Из **точного E74 дерева** `02938cb5e958a2c07107ac89dc15c84547cf81e7`:

1. [E76: arm и владение задачей](https://github.com/Qweasd123tg/proteus-modules-dot/tree/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d76-exact-attempt-lifetime): `0001-selected-text-arm.patch` → `c87f2ccfbeab1cd31517f497d0ad3ed4ea97ed25`, затем `0002-own-consumed-job-until-shutdown.patch` → `cdd357706e902075300aecc88a2a7221b0dcb5fb`.
2. [E77: интеграция](https://github.com/Qweasd123tg/proteus-modules-dot/tree/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d77-native-selected-text-reopen): `0001-integrate-selected-text-once.patch` → **`5ab2dacd0021fc047b5e745835001966dc4bc754`**. Сверить `git write-tree` после применения в отдельном индексе/рабочей копии. `Cargo.lock` SHA-256 `83835bab88005080ce2b2e900916bb8ddc1bf7047d603f8ca3177606474da30a`.

Если есть только E70: [E74](https://github.com/Qweasd123tg/proteus-modules-dot/tree/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d74-one-listener-pinned-read) задаёт точную базу `a0d6d5cd2736cb59be6732e51e415468c69e5d28`, затем `0001-pinned-attach-preparation.patch` → `7b8954aff74bc90fc400b6ceff678e0e0c110dd5`, `0002-neutral-confirmed-read.patch` → указанное E74 дерево. [E70](https://github.com/Qweasd123tg/proteus-modules-dot/tree/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d70-neutral-workspace-ready/core) применяется к E67 `bcea86bebf5d3b9e0e550e3d739bf8f0484b2467` двумя патчами Core по порядку. Эти SHA — **деревья**, не обещанные коммиты upstream. Если ни одной точной основы нет, нужен отдельно переданный проверенный исходный снимок либо полная проверенная цепочка до неё; один E77 patch на свежем `main` не годится.

### Сборка и входы

На Linux x86-64, Rust **1.95.0**, отдельная копия и Cargo-кэш. Точный Core lock без Git-зависимостей; до изоляции можно заполнить кэш командой `cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu`. Не обновлять lock, не переносить реальные профили и не запускать стенд с обычной моделью. Проверка доступности toolchain/места на компьютере оператора здесь не выполнялась.

Из [точного пакета E67](https://github.com/Qweasd123tg/proteus-modules-dot/tree/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d67-explicit-confirmed-text) взять `controlled-bench-approved-worker.json` (SHA-256 `c830506c835341d10f200b4cc12f89c9ab8ca1289970eba7dc857bbe69e194c6`) и `controlled-bench-approved-descriptor.json` (SHA-256 `ac54779caac79d626f3b774d2a14d9b49007ca1f5458bf052a13fc873900e777`). Подставить абсолютные пути к этим двум файлам; оба описания передаются как содержимое, worker pin как путь:

```sh
PROTEUS_APPROVED_WORKER_PIN="$WORKER_PIN_FILE" \
PROTEUS_APPROVED_READER_DESCRIPTOR="$(cat "$DESCRIPTOR_FILE")" \
PROTEUS_APPROVED_WRITER_DESCRIPTOR="$(cat "$DESCRIPTOR_FILE")" \
CARGO_INCREMENTAL=0 \
cargo +1.95.0 build --locked --offline --jobs 2 -p proteus-core --bin proteus \
  --no-default-features \
  --features private-neutral-workspace,private-pinned-installed-reader,private-workspace-confirmed-text-once \
  --config profile.dev.debug=0
```

Это профиль **dev, debug=0**. `--release` и новая версия компилятора не воспроизводят квитанцию. Для прежнего [E77 ELF](https://github.com/Qweasd123tg/proteus-modules-dot/blob/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d77-native-selected-text-reopen/build-receipt.json) зафиксированы 98 900 184 байт и SHA-256 `cb58d629dfb3c4443e8f5e8c9c397bca176e241704dbe0cd87a863a80165bfcd`. Перенос пути/линкера/хоста может изменить ELF. Несовпадение нельзя скрывать под старой квитанцией: нужен проверенный исходный бинарник или новая независимая квитанция сборки, новое ручное утверждение пинов и отдельная проверка. До выдачи Desktop-пинов сверить фактический ELF и этап подготовки.

**Modules не пересобирать для прежней пары.** Нужен сохранённый E66 nonfixture worker (дерево `d4208992d4efcbee7f935faac3b03af29bff5df8`, 65 879 112 байт, SHA-256 `d6e185e2e7a89f8a4e5c26dffc9b20b2de60f7af586cdb5a406c8dbd8e4e1d08`), его архив и квитанция, плюс отдельная пара E65 только для синтетического засева. Эти артефакты были проверяемы на стенде, в патч-репозитории их нет. Рецепт пересборки E66 — `cargo build --locked --offline --no-default-features --features private-installed-worker -p proteus-session-storage-module --bin proteus-session-storage-module` с Rust 1.95.0, с точными локальными overlay Cargo.toml/Cargo.lock (шесть зависимостей на закреплённый Core), из [квитанции E66](https://github.com/Qweasd123tg/proteus-modules-dot/blob/6e89491685b3158f592ebb2de7fb7cf167f6ca1d/p4-session-cutover/e2d66-explicit-nonfixture-readonly/build-receipt.json). Новые байты Modules не пройдут встроенный пин E77; эталонный воркер не заменяется результатом этой команды без нового независимого утверждения и пересборки Core.

Ранее совпавшую пару прогнали на обеих синтетических историях (JSONL и SQLite): один ход и холодное открытие прежнего UUID. Это не проверка новой Desktop-сборки, выпуска или рабочего профиля.
