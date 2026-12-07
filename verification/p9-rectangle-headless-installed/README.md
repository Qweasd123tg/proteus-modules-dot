# P9 / PR19–20: пакет прошёл путь от установщика до обычного хода после перезапуска

Desktop `f6edc7231940092f83b4f99b05ed24acb20cf3d2`; Core tree `df224f14a01ac24aaa480e3d6ebd897963753366`. Успешный локальный headless-запуск, не полная проверка P9.

CLI вызывает штатные Rust-функции `catalog::install::prepare` и `component::prepare`. Бинарник rectangle, его манифест и экспорт взяты из уже собранного SDK-примера. Путь и экспорт в POST Core поступили из созданной установщиком квитанции, а не из исходной папки. До явного выбора инструмент не предложен модели. После выбора обычный ход вернул 11×17=187. Первый Core штатно завершился. Удалена только временная **копия** входного каталога. Новый Core с прежним профилем сохранил старые сообщения, права и выбор инструмента и получил 187 вторым обычным ходом. В журнале два различных вызова; SHA-256 установленного независимого файла проверен по манифесту и входному ELF (см. native-result.json).

Установщик собран из исходников отдельным небольшим бинарником, **не** полный Desktop. Взяты без изменений непосредственно исполняемые функции подготовки, проверки манифеста, копирования папки и публикации. Адаптер задаёт синтетические Source, Catalog, Entry и изолированные Locations; внешние ветки сборки из исходника, Agent Plugins и клиентских расширений не исполнялись и имеют заглушки. Интерфейс sha2 заменён в тесте на SHA-256 из системной libcrypto. Список исходных Git blobs и диапазонов см. в source-provenance.json. Не проверены загрузка Git/ZIP, окно каталога, запись настроек Desktop, графическая активация и portable/release. Использованы локальная тестовая модель, reference-модуль и реальный JSONL-модуль.

Для повтора: сохранить каталог исходного внешнего rectangle-примера с package_check.py и registration_check.py и его invocation-proof/model.py. В независимой копии примера заменить invocation-proof/check.py на installed-check.py из этого пакета. Собрать installer из native/src/main.rs (Rust 2024, аналогичные serde/serde_json/uuid/anyhow/proteus_contracts, link libcrypto). Затем в отдельной временной папке выполнить:
```sh
python3 -B example/invocation-proof/check.py --installer /abs/installer --package /abs/rectangle-package --core /abs/proteus --core-source /abs/Proteus-core --reference /abs/reference-module --storage /abs/session-storage-module
```
