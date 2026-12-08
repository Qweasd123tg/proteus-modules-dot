# P8 / PR17: первое холодное чтение контекста не пишет в журнал

Прежний тест запоминал байты журнала уже **после** первого холодного чтения. Теперь он убеждается, что готового кэша ещё нет, и сравнивает журнал побайтно до и сразу после первого запроса. Создание производного кэша по-прежнему ожидается, проверка реестра живых чатов сохранена.

На Core `058bf7ffea5f9e2a661028f47318dd9da84c7d3b` с тестовым изменением (дерево `aef087715bba404353ad9980d12cf0ee6bd15770`) прошёл целевой **1/1 нативный Rust-тест**; результат около 0,10 с, 852 других теста не запускались. Настоящий JSONL-воркер, синтетическая история, обработчик HTTP вызывается внутри тестового процесса. Не замер, не внешний сокет, не проверка SQLite или установленной поставки. Исходники продукта не меняются.

```sh
git apply /path/to/0001-check-first-context-read.patch
export PROTEUS_TEST_REFERENCE_MODULE=/path/to/proteus-reference-module
export PROTEUS_TEST_SESSION_STORAGE_MODULE=/path/to/proteus-session-storage-module
cargo test --locked -p proteus-core --lib \
  app_server::http::tests::session_reads::route_context_can_read_requested_cold_session_without_changing_live_registry -- --exact
```

Проверенные SHA‑256: патч `37a3cf3c5e673dc934a612f6671ea3e006a830ff7a717a85a6b52f8d48a5da6c`; тестовый Core ELF `e48bc9898519fd3767fcb083a39cfd5497edd58d2d47ea7d65d7680d61ce3eaa`; reference `1ae9af35977b10c6e132da9bf6fedde13b69088b15a8406f87f3298a4cba2b4c`; JSONL `c66ad69ff2fc72712f609109e586f006872d5f46cbe20ec3fae00faaaa9c2a3d`. Без этих тестовых воркеров включается ошибка настройки, до утверждения о журнале тест не доходит.
