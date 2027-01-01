# Проверка #09 на штатном входе Proteus, без провайдера

Первый headless A/B выполнен: [отчёт](NATIVE-READOUT.md).
Не запускать новый прогон, пока активна эксклюзивная сборка/замер или нет точной пары.
Стенд не собирает, ничего не устанавливает и не пишет в пользовательские сессии.

## Что проверяется

Один настоящий процесс Core принимает адресованные HTTP-запросы и отдаёт SSE.
Возобновляется корректный журнал, подготовленный через штатные SessionStore и
отдельный нативный worker Conversation. Один ход `read_file payload-A.txt` проходит
через настоящий `coding.codex_loop`, штатные context, policy и file_tools.
Провайдер — **штатный нативный Fake**, а не подставной HTTP-сервер.
Первый `model.stream` даёт базу текущему транспорту; tool возвращает короткий
ответ, второй `model.stream` того же хода получает тот же длинный префикс
и маленький суффикс (это проверяется, а не предполагается). Это не замер
холодного открытия транскрипта и не освобождение памяти воркера.
Все наблюдаемые subprocess учитываются, HTTP-контроллер находится снаружи.

Изолированные HOME/PROTEUS/XDG/TMPDIR без наследования токенов/прокси.
Слушатель только 127.0.0.1 на свободном порту с временным токеном. Профиль
ограничен Fake/read_file в искусственном workspace; никаких shell, web,
ключей или ослабления системной изоляции. История старых tool calls не
выполняется повторно. Реально выполняется только чтение искусственного файла.

| Сценарий | Назначение |
|---|---|
| `ordinary` | Большой контекст без специального hook: холодная база и тёплое расширение внутри одного хода. |
| `small` | 4 пары в истории, путь ниже ref-порога. Без ожидаемого RAM-выигрыша, тот же инструмент и результат. |
| `late` | В ответ второго BeforeModel заменяется одна старая текстовая часть рядом с концом; прежний MessageId, новый PartId, все immutable поля сохранены. Хук не изменяет старый хранимый чат. |
| `two-stop` | Stop A после первого chunk тёплого запроса, пока B активно стримит; критерий: A отменён, B успешен, без повторов и таймаутов. |
| `two-prepare-stop` | Stop A сразу после ToolFinished. Записывается порядок относительно второго ModelRequestPrepared; это проверка управления в раннем окне, не гарантия отмены *внутри* writer. |

Python hook **только** для серии late, одинаковый в обоих плечах.
Двухадресная проверка: два клиента SSE и UUID, **один Core**. Не обещает, что
оба адреса в штатной конфигурации делят один PID модели или одну очередь;
гонки конкретной writer-очереди отдельно проверяет native-тест протокола.

Основной корпус: по 4 000 синтетических пар call/result (128 байт ответа,
ниже порога охлаждения отдельных частей), плюс начальный user и опорная
assistant строка. Как в старом local Fake history-scale профиле, compactor не
подключён. Это искусственная допустимая длинная модельная проекция. Если
реальный профиль всё равно компактизирует сильнее, выигрыш в него не переносить.
Стоит сравнить 1 000/2 000/4 000 пар и накопить данные о фактических model rows
рабочего профиля, не о числе видимых строк. Не увеличивать лимиты вокруг патча.

## Точные артефакты

- Core A: чистый `ae27db25edd2b7282f78f883093789c5dda95d36`.
- Core B: тот же tree + только #09 с SHA-256
  `d1b622a97ad0c95d45b1f7e3429094bea778191266d79a569009666cb1bbb587`.
  Не подмешивать другие RAM-ветки или диагностические probes. Подтвердить
  `git apply --check` на A и фактический `git diff --binary HEAD` на B;
  добавить новые пути через `git add -N` перед сравнением diff. Не путать
  с экспериментальным append-only v1.
- Одинаковые lockfile, Rust `1.100.1`, target x86_64-unknown-linux-gnu,
  release-профиль, фичи, linker и настройки аллокатора. Сборки выполняются
  `--locked --offline` последовательно. Source checkout с примерами
  проверяется на точный pin, A/B SHA проверяются дважды.
- Общие нативные executables `proteus-reference-module` и
  `proteus-session-storage-module` из Modules
  `2d8220093ce7c48328e663cfd858d8e7a21ae3dc`. При переиспользовании
  проверьте их исходный build receipt. SHA и ELF magic сами по себе не
  доказывают сборку из этой ревизии.
- В отдельную рабочую копию stock Core положить `seed.rs` как
  `crates/proteus-core/examples/model_prefix_fixture.rs`. После освобождения
  стенда собрать:
  `cargo +1.100.1 build --locked --offline --release -p proteus-core --example model_prefix_fixture`.
  Используется штатный `examples/support/session_storage.rs`. Этот example
  не входит в A/B Core и один раз создаёт immutable seeds для обеих версий.
- Заполнить `release-pair.json` из **фактических** build receipts.
  Не ставить признак verified без сверки. Схема:
  ```json
  {
    "schema": "proteus/09-native-release-pair/1",
    "profile": "release",
    "target": "x86_64-unknown-linux-gnu",
    "core_git_sha": "ae27db25edd2b7282f78f883093789c5dda95d36",
    "modules_git_sha": "2d8220093ce7c48328e663cfd858d8e7a21ae3dc",
    "rustc_vv": "<точный вывод rustc +1.100.1 -vV>",
    "cargo_lock_sha256": "<sha256 stock Core Cargo.lock>",
    "identical_build_flags": ["--locked", "--offline", "--release"],
    "identical_features": [],
    "verified_only_patch_diff": true,
    "binary_and_patch_sha256": {
      "before": "<sha256 ELF A>", "after": "<sha256 ELF B>",
      "reference": "<sha256 worker ELF>", "storage": "<sha256 worker ELF>",
      "seeder": "<sha256 seeder ELF>", "patch": "<sha256 проверенной правки>"
    }
  }
  ```

## Запуск после освобождения стенда

Все пути абсолютные, каталог результата новый. Lock должен быть общим
для всех работ стенда; если текущая release-сборка не брала его, дождаться её
завершения отдельно. Conversation хранит рядом с каталогом сессии отдельный ledger и проверяет
её полный путь. Поэтому сохраняется **целиком** синтетический config root,
а перед каждым плечом его физическая копия возвращается на **тот же путь**
до запуска. Никаких ручных правок ledger и hardlink.
Убедитесь, что места хватит: результаты не содержат сборку, но берут
по копии seed на запуск. Не удаляйте пользовательские профили.

```sh
common=(
  --core-source "$CORE_SOURCE" --before "$STOCK_ELF" --after "$CAND_ELF"
  --reference "$REFERENCE_ELF" --storage "$CONVERSATION_ELF" --seeder "$SEEDER_ELF"
  --patch "$CHECKED_PATCH" --receipt "$RELEASE_RECEIPT" --lock "$STAND_LOCK"
)
# Малый функциональный pilot; без тайминга/PSS.
python3 -B bench.py "${common[@]}" --workload small --capture prove \
  --fixtures "$LAB/seed-small" --out "$LAB/proof-small"

for scenario in ordinary late two-stop two-prepare-stop; do
  peers=one; case "$scenario" in two-*) peers=two;; esac
  python3 -B bench.py "${common[@]}" --workload "$scenario" --capture prove \
    --fixtures "$LAB/seed-$peers" --out "$LAB/proof-$scenario"
done
# Для финала 20+ пар на сценарий; по умолчанию 6 только для пилота.
python3 -B bench.py "${common[@]}" --workload ordinary --capture memory --repeats 20 \
  --fixtures "$LAB/seed-one" --proof "$LAB/proof-ordinary/manifest.json" --out "$LAB/ordinary-memory"
python3 -B bench.py "${common[@]}" --workload ordinary --capture timing --repeats 20 \
  --fixtures "$LAB/seed-one" --proof "$LAB/proof-ordinary/manifest.json" --out "$LAB/ordinary-timing"
# Аналогично для small/late/two-* с их собственным proof и seed.
```

Proof — штатные PROTEUS_HISTORY_TRACE=1 и PROTEUS_MODEL_REQUEST_TRACE=full,
без выдачи метрик производительности. Именно фактический журнал /analysis
после завершения проверяет canonical tool rows, семантику префикса и суффикса. После отключения замера и остановки Core
отдельный штатный native reader подтверждает те же первые записи и model
rows при холодном повторном чтении.
В ordinary/late — у двух реальных исходящих model stream первый seed без hit,
второй scoped ref hit, одинаковый порядок режима, fallback и очереди.
Штатная трасса **не** отличает ускоренную внутреннюю сборку от старого
ordered matcher при идентичном выходе; не приписывать base_hit новой правке.
В timed ветках — только обычное поведение журнала, те же row counts/результаты,
без probe-переменных. Если проекция другая или hook ошибся — серия не зачтена.
Диагностический trace не использовать для времени/памяти: он сам делает
дополнительный проход по JSON и синхронно пишет.

## Приёмка

- Отдельно **всё headless дерево**, холодная фаза до результата инструмента,
  тёплая ToolFinished → первый текст, полный ход и простой на 5–10 с.
  Stop → ACK и Stop → подтверждённое durable settlement — разные вещи.
  Seed/холодный запуск может определять общий пик даже при большом локальном
  выигрыше второй фазы. Если общий пик не двинулся, так и писать.
- Memory: целевой шаг 20 мс, одновременный обход дерева, не сумма VmHWM.
  Разделять Pss_Anon, файловый PSS, RSS и SwapPSS. Нет ≥3 полных замеров
  либо промежуток >80 мс — нет числа для фазы. Не называть sampled peak
  аппаратным максимумом. Timing отдельно, без /proc census.
- Перемешанные A/B и B/A, A/A контроль шума, 20+ валидных пар для p95.
  Порог предлагается **до запуска**: например, снижение анонимного пика
  всего headless дерева ≥15 МиБ и больше разброса A/A, без роста медианы
  >5% и p95 >10% или >20 мс на быстрых путях (допуск больше абсолютного/
  относительного). p95 выборки не доверительный интервал. Фазовый выигрыш,
  не видимый на строгом масштабе пользователя, остаётся кандидатом.
- Для утверждения про GUI пройти отдельно тот же корпус с Desktop и тем же
  Core. Эта проверка **headless**: не FPS, не браузер, не рабочая онлайн-модель.
