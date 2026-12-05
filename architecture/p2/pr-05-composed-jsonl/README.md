# PR05: тот же реальный результат Core на JSONL

**Необязательный нативный тест, не новый API.** Использован тот же настоящий результат Core-воркера, что и в [проверке SQLite](../pr-05-composed-test/README.md): 177 байт, SHA-256 `936a93e8f137f47e3185f5d862e7319c9d4040b4f2b42cc40c5e9d8a3d43cb68`. Движок JSONL записал результат через общий код кадров и обычный замок; до подтверждения тест остановил только собственного писателя. В новом процессе входного файла больше не было. По прежнему ID восстановлены те же 188 байт, что и на SQLite: `63c1da0312a0e789917b1de397868407c3e7f4be4c905c06b0fa63cfc8ac94fc`. Ровно одна строка, повтор ничего не дописал. При обрыве до LF результата не было и проверенный писатель удалил только хвост. Оба отдельных контрольных теста SQLite/JSONL тоже прошли: **3/3** всего для этого прогона.

Точная основа Modules: тестовый слой [PR04h](../pr-04h/README.md) на 04g, дерево `228cfc3afa880bdb15319fd73a1307e2b3ac7f81`. Результат после этого патча `b8377f788ad36007ebff3b2c0e2613012c93510b`. Не накладывайте на него необязательный SQLite-композиционный патч: это раздельные нативные прогоны с общим producer-входом.

Для воспроизведения сначала [получите candidate.json из реального Core-воркера](../pr-05-composed-test/producer.md), затем в подготовленной временной копии Modules с теми же локальными зависимостями Core:

```sh
git apply --check /путь/05-jsonl-composed-test.patch
git apply /путь/05-jsonl-composed-test.patch
receipt="/абсолютный/путь/candidate.json"
PROTEUS_RECORD_STORE_CORE_FIXTURE="$receipt" \
PROTEUS_RECORD_STORE_CORE_FIXTURE_SHA256="$(sha256sum "$receipt" | cut -d' ' -f1)" \
cargo test --offline --locked -p session-storage --lib \
  backend::jsonl::receipt_proof::jsonl_composes_real_core_result_and_recovers_only_complete_receipt \
  -- --exact --ignored --nocapture
```

В main, публичную настройку или приложение тестовый вход не добавляется. Это подтверждение составного сценария на обоих движках, а не гарантия внешних побочных эффектов или холодного запуска целого продукта.
