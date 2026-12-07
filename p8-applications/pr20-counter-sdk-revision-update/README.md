# P20: один внешний инструмент, две ревизии Rust SDK

На одном и том же настоящем Core `a08def9` проверена замена **разных исполняемых файлов** через публичный `/config/builder`. Старый SDK `63f85719`, новый SDK `b657bfd7`. Исходник счётчика P5 одинаковый; в обоих случаях SDK без host features, контракт `tool/v7`, версия пакета `0.1.0`, схема SQLite v1. Это проверка совместимости конкретных сборок, не обновление версии пакета или миграция схемы.

## Входы и повтор

Linux x86-64, Python 3.11+, Git и сохранённый инструментальный набор Rust 1.95.0. Приведённые пути обозначают локальные входы, без импорта пользовательского профиля. `build-old.py` делает одну компоновку из уже существующих зависимостей штатного исторического Cargo-графа; ни одного запуска Cargo. Lease и проверка места предотвращают параллельную тяжёлую компиляцию на том же стенде. Не используйте текущий профиль или каталог установки пользователя.

```sh
mkdir -p /path/to/empty-test-output
python3 build-old.py \
  --cargo-events /path/to/old-locked-build/debug-worker-resume.log \
  --target-debug /path/to/old-locked-build/target/debug \
  --toolchain /path/to/rust-toolchain-prefix \
  --example-source /path/to/stateful-counter/src/main.rs \
  --lock /path/to/existing-build-lock \
  --out /path/to/empty-test-output \
  > /path/to/empty-test-output/old-native-build.json

python3 stage-old.py \
  --modules-source /path/to/Proteus-modules \
  --old-native /path/to/empty-test-output/proteus-example-stateful-counter \
  --old-build /path/to/empty-test-output/old-native-build.json \
  --author-manifest /path/to/stateful-counter/Cargo.toml \
  --out /path/to/empty-test-output \
  > /path/to/empty-test-output/old-stage.json

python3 check.py \
  --old-stage /path/to/empty-test-output/installed-old \
  --old-stage-receipt /path/to/empty-test-output/old-stage.json \
  --stage /path/to/p19/installed --receipt /path/to/p19/staged-receipt.json \
  --core /path/to/proteus --core-source /path/to/Proteus-core \
  --reference /path/to/proteus-reference-module \
  --storage /path/to/proteus-session-storage-module \
  --scratch /path/to/empty-test-output
```

Компиляция использует старые `serde`, `serde_json` и `proteus_module_sdk` **из одного** Cargo-транскрипта; новый счётчик уже собран в P5 на новом наборе и упакован в P19. `stage-old.py` берёт только авторские метаданные из Cargo.toml и применяет настоящий `package.py --no-build --install` на точном дереве Modules. Cargo.toml в этой проверке не описывает собственно запуск rustc. `check.py` принимает именно проверенные ELF и манифесты по независимым SHA, а не по одному лишь пути/версии из пакета. Сборка не заявляет битовую воспроизводимость с произвольных путей и установок.

## Проверка

1. Старый процесс записывает в выделенную SQLite запись `alpha`, ревизию 1 и значение 5. Отдельное read-only чтение проверяет фактические таблицы, `application_id`, версию формата и единственную квитанцию операции.
2. Смену пути через `component_packages[].replace` выполняет реальный localhost Core. Сначала он отклоняет устаревшую команду и неверный физический путь (оба HTTP 400), затем принимает новую проверенную установку. Старая тестовая копия ELF скрывается. Профиль отличается только путём компонента.
3. Два новых процесса с новым ELF отдельно читают сохранённое значение и повторяют ту же записанную операцию. Оба возвращают ревизию 1 и значение 5. Квитанция по-прежнему одна; байты этой SQLite и исходного журнала контрольного чата не изменились. Каждый новый CLI-ход может записать собственную историю: это не утверждение, что приложение нигде ничего не записало.

Нет проверки общего контракта SDK для других модулей, миграции SQLite, обратного направления, Desktop, Portable или политик выдачи прав. Пакеты и состояния синтетические, сервер только на localhost. Никакие реальные рабочие файлы не заменяются.
