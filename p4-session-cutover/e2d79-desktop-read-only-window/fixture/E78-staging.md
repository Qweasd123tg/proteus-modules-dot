# E78: нативный Desktop, два холодных открытия и закрытия

Сценарий для будущей сборки, не готовое окно. В этой работе Core, Desktop и графический сервер не запускались. Проверены только форма synthetic fixture и независимый разбор наблюдений. Для положительного результата нужен реально собранный финальный launcher + coordinator + owned backend и наблюдение фактического mount/close. E76 lexical gate, E77 reaper parser и E78 source-only patches по отдельности этому не равны.

## 1. Изолированная сборка

Нужна отдельная Linux VM/namespace с одним lo, пустыми собственными HOME/XDG, без пользовательских IPC/socket mounts, credentials и внешней сети. Не запускать в обычном пользовательском профиле, не менять сетевое окружение хоста или его композитор. На этой машине E78 сборка блокируется запасом диска, установленным toolchain и отсутствием нативной графической среды; подробности в [E78 stand](../pr11e2e78-desktop-stand/README.md). Работать из полного чистого checkout Desktop abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10, не из частичного архива. Проверять финальный полный tree, Git diff и патчи по независимой квитанции. Не складывать частичные hashes в один итоговый.

Состав финальной пары: E71 catalog + tab stamps; E72 exact resume, durable codec и adapter; E74 owned v3 writer, WindowGroup adapter и startup; E75 strict pinned prefs; E76 удержание custody и main gate; E77 native reaper; E78 checked fixture entry, pass, owned supervisor и финальный coordinator/mount. Ветки с изменениями admitted.rs перекрываются; применять уже проверенную совместную композицию, а не сливать вслепую. Если финальный dispatcher ещё не подключён, это блокер, а не повод открыть stock fallback.

## 2. Настоящие (синтетические) E77 данные

Нужны E77 Core tree, build receipt и archive; проверяются семь features, включая private-workspace-confirmed-text-once, оба независимо зафиксированных storage descriptor и worker pin. Compact headroom не снижать: понадобится место под настоящую временную pair и прежний floor. Владелец стенда может сперва заменить режим в команде на --check-inputs (только чтение). Следующий режим **создаёт и засеивает** новые тестовые Core истории и должен быть отдельно разрешён; он не запускает Desktop. Пример:

~~~sh
ROOT=$(mktemp -d /tmp/proteus-e2d56-XXXXXXXX)
exec 9<"$RECOVERY/native.lock"
flock -x 9
PYTHONDONTWRITEBYTECODE=1 python3 "$RECOVERY/pr11e2e78-desktop-oracle/stage_fixture.py" \
  --stage-synthetic --root "$ROOT" --backend jsonl \
  --core-tree "$E77_TREE" --core-receipt "$E77_RECEIPT" --core-archive "$E77_ARCHIVE"
~~~

SQLite — отдельно свежий root и --backend sqlite. Подготовщик использует только закреплённые E65/E67 synthetic seeds, физическую поставку E77 и local Fake reference relay. Амбиентный PROTEUS_BIN или настоящий провайдер не используются. Новый strict manifest E78 содержит backend и release_stamp; использует настоящие оригинальные <root>/<backend>/{config/profile.json,workspace} и <root>/runtime/releases/<stamp>/proteus, а не несочетаемый старый layout paired/proteus. Ни donor, ни profile, ни workspace **после создания не перемещать**: authority leaf привязан к исходным абсолютным путям. Синтетический Ready сформирован тестовыми данными, не доказывает нативный жест/publish. В режиме по умолчанию fixture **не имеет write_target**.

## 3. Compile-pin и два настоящих запуска

В независимо проверенном staged tree полного Desktop использовать закреплённый Rust/Cargo и готовый offline cache. Не подменять зависимости. Пример диагностической dev-сборки без Ghostty, не доказательство штатной Portable:

~~~sh
TREE=$(git write-tree)  # только после независимой сверки staged tree композиции
export PROTEUS_E78_FIXTURE_MANIFEST_SHA256=$(sha256sum "$ROOT/manifest.json" | cut -d' ' -f1)
cargo build --locked --offline -p proteus-native --bin proteus-native --no-default-features --jobs 2
unset PROTEUS_E78_FIXTURE_MANIFEST_SHA256
~~~

Сохранить реальную build receipt с ключами base_commit, source_tree, desktop_sha256, fixture_manifest_sha256. verify.py сверяет ответ и ожидаемые исходные пины, не выдаёт произвольную квитанцию за подпись:

~~~sh
PYTHONDONTWRITEBYTECODE=1 python3 "$RECOVERY/pr11e2e78-desktop-oracle/verify.py" \
  --root "$ROOT" --desktop "$DESKTOP_BIN" --desktop-receipt "$DESKTOP_RECEIPT" \
  --source-tree "$TREE" > "$ROOT/launch-confirm.json"
~~~

План печатает аргументы, не запускает приложение. Запускать через os.execve(argv[0], argv, env_allowlist) под независимым наблюдателем, без ambient env. Отдельный приватный Wayland socket допустим как --wayland-socket <basename>; не передавать настоящий DISPLAY. Два раза только --internal-synthetic-paired-startup <root> **без --write-once**. После первого exact mount закрыть окно в своём изолированном дисплее или вызвать предусмотренный close у controller. Дождаться scoped proof и только потом стартовать новый Desktop/Core с тем же immutable manifest. Второй тоже штатно закрыть. Нельзя заменять close на pkill, pipe EOF или обещание BackendGuard Drop.

## 4. Наблюдения, не заглушки

Для verify.py --observed native-observed.json нужны два настоящих объекта со схемой как в test_oracle.py:observation(), не сами тестовые объекты. Записать идентичности (PID,start_ticks,physical path), реальный Core exec argv (bearer вычеркнуть), одно точное POST /resume, соответствующий ID/ответ **до** mount, исходные UUID и transcript/revision из независимого чтения установленного view. SessionOpened UUID не возвращает. Зафиксировать старый процесс/дерево ушедшими и lock доступным после доказательства. Для cgroup — наблюдение одного и того же pinned scope, owned before spawn, populated=0 и настоящий wait; для отдельного dedicated subreaper поддерживается только подтверждённый exclusive-child ECHILD, а не отсутствующий PID. GUI-кадр отдельно: окно или HTTP не доказывает фактически видимый transcript.

После событий verify.py дополнительно проверит настоящий donor/sibling/custody, E63 физические Control/receiver rows, количество model frames и байты legacy prefs/audited v3. Отрицательные прогоны (mis-pinned manifest, другой UUID на том же пути, Blocked sidecar, close при pending reaper) проводить только в новой синтетической fixture, не подменять существующее XDG. До получения этих независимых нативных результатов не считать кодом подтверждёнными restart, default Desktop, write-once или работу на пользовательском профиле.
