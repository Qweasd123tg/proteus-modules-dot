# Совместный headless прогон P5, P7 и P8 на свежей сборке

Core `b657bfd7cbf9f11ad3853893392ffa1afe95f492` с [единым пакетом P5–P8](../p5-p8-fresh-pair/) и [тестом SSE](../../p8-applications/pr18-sse-history-check/), точное дерево `42967f3ed5ea412e57fa0fff891de4ebafaed29c`. Собран штатный бинарник `proteus`, не тестовая библиотека. Для обеих пар используется Modules `ecb475ea49769dac060123b209f2fa4f4916dc21`: один воркер без изменений и один с [исправлением повторов вложений](../../p5-extensions/pr13-admit-blob-retry-before-writing/), дерево `43cb54a16c1235235746fcfd50d53aa9f24cce72`.

- **P8:** в отдельном процессе на локальном сокете HTTP после холодного старта `/resume/stream` успешно завершился без ранней страницы. Затем `GET /events` передал правильные сообщения и курсор; второй запрос восстановил их. Байты журнала не изменились. Прошли обе версии воркера.
- **P5:** на свежем CLI с исправленным воркером повторены семь сценариев [подключения внешнего счётчика](../../p5-extensions/pr13-configured-counter-app/). Профили, повтор и отказ при несовпадении владельца дали тот же результат. Это доверенные временные профили, не проверка OS sandbox.
- **P7:** на той же паре повторены [оба порядка](../../p7-coordination/pr16-external-workflow-order/) реальных дочерних задач: A → B и B → A, одинаковый итог. Не заменяет встроенный координатор.

Сборка Core: `cargo build --locked -p proteus-core --bin proteus`. Сборка Modules: `cargo build --locked -p proteus-session-storage-module --bin proteus-session-storage-module`. Скрипт ниже сравнивает контрольные суммы с проверенными экземплярами; при другой сборочной среде сначала сверьте деревья и закрепите новые хеши.

```sh
python3 verify-loopback.py --core-source /path/to/core --cli /path/to/proteus \
  --reference /path/to/reference-module --upstream-worker /path/to/stock-worker \
  --p5-worker /path/to/patched-worker --scratch /path/to/stand
```

Для старых P5/P7 репродукторов проверены те же исходники, но с контрольными суммами CLI и воркера из [этого отчёта](verification.json). Для старта пользовательского GUI или закрытия Portable этот прогон недостаточен.
