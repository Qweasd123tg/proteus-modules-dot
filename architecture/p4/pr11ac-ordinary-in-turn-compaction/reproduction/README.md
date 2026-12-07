# Воспроизведение на чистом стенде

Работать в одноразовых копиях, не в пользовательских рабочих деревьях. История создаётся тестом; старые базы, файлы сессий и внешний провайдер не нужны. Рецепт относится к PR11ac на стенде, не к установленной поставке.

1. Возьмите из этого PR дерево пакетов на коммите `0149febb52fbbc724fadb39588949704b8058d78`. Закреплённый Core: `339d1582ac9b197b5c83e000545daf628b0e1bef`, закреплённый Modules: `d6375caeeb948e7da9d495f2fe224e7d500ad25c`.
2. В чистом Core примените `core-source.tsv` по порядку. Первую строку состава формируют объединённые байты `01-core.patch` … `16-core.patch` из `architecture/p3/native-source-capsule-312df7fb/` в числовом порядке. Для каждой строки сверить SHA-256, `git write-tree` до и после `git apply --index --check` и `git apply --index`. Не использовать автоматическое устранение конфликтов. Получится `9989b11fda8fa8e14eb35fa0f5c88756af50f479`.
3. Аналогично примените `modules-source.json` к чистому Modules; сверяйте SHA-256 и выходное дерево. Получится `514a470985cd13473e3a8b7d5d915c087f1f8f01`. В **отдельном экспорте** этого дерева примените два Cargo-патча из этого каталога. Они предполагают, что из корня экспорта путь `../../core-aa` ведёт к результату шага 2. Они не являются изменением Modules upstream.
4. Соберите отдельно worker, закреплённым Rust/Cargo 1.95.0. Запускайте одну тяжёлую сборку одновременно, не более двух задач. Не переписывайте lock.
   ```sh
   cargo build --locked --jobs 2 -p proteus-session-storage-module \
     --bin proteus-session-storage-module --no-default-features
   ```
5. Создайте полный отдельный экспорт Core из дерева шага 2, примените патч из `patches/`. Передайте локальному тесту абсолютный путь к worker со шага 4; снимите тестовые переменные других fixtures, чтобы был выбран только обычный JSONL worker:
   ```sh
   unset PROTEUS_TEST_REFERENCE_MODULE PROTEUS_TEST_MODULE_BINARIES PROTEUS_MODULES_SOURCE
   export PROTEUS_TEST_SESSION_STORAGE_MODULE="$WORKER"
   cargo test --locked --offline --jobs 2 -p proteus-core --lib --features private-conversation \
     core::runtime::tests::ordered_compaction::ordinary_chat_samples_again_from_acknowledged_compaction \
     -- --exact --nocapture
   ```

Зависимости Core должны быть заранее загружены по закреплённому Cargo.lock. На Linux требуется lld; подходящий `ld.lld` входит в каталог `lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld` официального Rust. Контрольный признак: указанное полное имя, ровно один выполненный тест, код выхода 0. При новой сборке SHA бинарника может отличаться; это новый результат, не оригинальный файл из квитанции. Обычный режим выбран конфигурацией теста, а не включением нового пути в продукт.
