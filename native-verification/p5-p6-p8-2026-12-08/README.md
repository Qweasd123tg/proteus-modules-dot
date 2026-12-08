# P5, P6 и P8: четыре нативных прогона на текущих исходниках

Core `058bf7ffea5f9e2a661028f47318dd9da84c7d3b` и Modules `ecb475ea49769dac060123b209f2fa4f4916dc21`: чистые рабочие деревья, Linux x86_64, Rust/Cargo 1.95.0. Фиксация SHA бинарников и деревьев: [provenance.json](provenance.json). Это новые сборки, не подстановка под контрольные суммы прошлых стендов. Core собран за 55,15 с с частично тёплым кэшем, два модуля за 2 мин своей сборкой. Это не замер ускорения приложения.

- **P5 / PR13:** два независимых чата. Сжатие сократило рабочий контекст с 5 сообщений до 3. После холодного перезапуска тот же чат продолжился с сохранённой выжимкой. При включённой подписке хук был вызван один раз; при явно пустой подписке не вызван. Исходный текст и прежние байты журнала не поменялись; новый ход добавился один раз. [Результат](p5/result.json).
- **P6 / PR14:** два PNG отправлены *одной* репликой. На JSONL и SQLite после двух штатных перезапусков оба файла остались побайтно прежними, в том же порядке и при той же реплике. Последующий текстовый ход не получил собственных вложений, но локальная модель видела обе картинки в контексте. [JSONL](p6/result-jsonl.json) · [SQLite](p6/result-sqlite.json). Это сохранность истории обычного чата, не восстановление отдельной фоновой задачи.
- **P8 / PR17:** команда `/note-view Зима 42` вернула одинаковый ответ типа `prompt` при HTTP → новый процесс stdio → новый процесс HTTP. В контрольном профиле без этой команды везде «unknown command». Две исходные строки, журнал и счётчик записанных обращений модели не изменились. Это предпросмотр, не отправка хода; реальная модель и инструменты не вызываются в этом сценарии. [Результат](p8/result.json).

## Как повторить

Исходники и lockfiles зафиксированы. SHA-256 `Cargo.lock` для Core: `0a4df2544fdb35df5da2fd822dbaf1bbceb6a648d175de97f01be3813d2b1175`, для Modules: `df16d0bb854b8a2227e401e2613a5a4eb11cdb0d07b51fc6b7a8e2eabd0843f7`. Собирать по очереди с `CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0`:
```sh
# Из Core:
cargo build --locked -j 2 -p proteus-core --bin proteus
# Из Modules:
cargo build --locked -j 2 -p proteus-session-storage-module -p proteus-reference-module --bins
```

Пути `$CLI`, `$REFERENCE`, `$STORAGE` указывают на соответствующие три бинарника, `$CORE_SOURCE` на указанное чистое Git-дерево Core, `$NODE` на Node (хеш в результате P5). Для архивной проверки используются ровно записанные ELF, а новая независимая сборка должна фиксироваться новым отчётом с новыми хешами. Каждый каталог `$SCRATCH/*` ниже ещё не должен существовать. Нужны Python 3, loopback и не менее 2 ГиБ свободного места в рабочем каталоге и `/tmp`.

```sh
python3 -B p5/check.py --cli "$CLI" --reference "$REFERENCE" --storage "$STORAGE" \
  --node "$NODE" --core-source "$CORE_SOURCE" --build-receipt provenance.json \
  --scratch "$SCRATCH/compaction"
for kind in jsonl sqlite; do
  python3 -B p6/check.py --kind "$kind" --cli "$CLI" --reference "$REFERENCE" \
    --storage "$STORAGE" --source "$CORE_SOURCE" --root "$SCRATCH/attachments-$kind"
done
python3 -B p8/check.py --cli "$CLI" --reference "$REFERENCE" --storage "$STORAGE" \
  --core-source "$CORE_SOURCE" --receipt provenance.json --pins-json provenance.json \
  --scratch "$SCRATCH/prompt-preview"
```

Отчёт и локальные сценарии на синтетических данных. Ни один из этапов целиком не закрыт.
