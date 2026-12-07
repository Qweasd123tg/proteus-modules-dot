# Proteus Desktop: точная сборка стенда E81, основа для E82

Это инструкция для оператора, а не выполненная сборка. Нужен отдельный Linux-стенд без доступа к реальным профилям, внешней сети или пользовательским IPC-сокетам. Эти шаги не обновляют `main`, штатный ярлык или Portable. Для сборки берите полный репозиторий **Proteus-harness/Proteus-desktop**; файлы патчей лежат в **Qweasd123tg/proteus-modules-dot**, а не в исходном Desktop.

| Что | Закреплённая ревизия |
|---|---|
| Desktop, чистый detached worktree | `abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10` |
| Dot, источник 17 патчей | `a81646291072e75993b1b054ab6d345f3cb2c689` |
| Итоговый индекс только 35 затронутых файлов | `5f55d3c6fcffeaecd7ab456edc3b8cea42d91903` |
| Библиотека Contracts из штатного Cargo.lock | `52222101f566875c8ca102a522130fa172d3bede` |

Все 17 патчей и 35 итоговых Git blob проверены по закреплённым исходникам. Индекс затронутых файлов **не** полный Git tree приложения. Патчи headless, тестовые пробы и staging-скрипт fixture не входят в эту серию. E76 0002 применяйте по контексту: не заменяйте целиком `windows.rs`, иначе потеряются актуальные проверки E72.

## Применить к отдельной чистой копии Desktop

Перед запуском подставьте абсолютные пути к уже имеющимся `DESKTOP`, `DOT` и `SERIES` (файл `desktop-patches.tsv` из этого пакета). Команда меняет **только** рабочее дерево и индекс выделенной копии Desktop. Для работы на другой ревизии это не рецепт миграции.

~~~bash
set -euo pipefail
base=abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10
dot_ref=a81646291072e75993b1b054ab6d345f3cb2c689
test "$(git -C "$DESKTOP" rev-parse HEAD)" = "$base"
if git -C "$DESKTOP" symbolic-ref -q HEAD; then echo "Нужен detached worktree" >&2; exit 1; fi
test -z "$(git -C "$DESKTOP" status --porcelain=v1 --untracked-files=all)"
test "$(wc -l < "$SERIES")" -eq 17
while IFS=$'\t' read -r path blob; do
    test "$(git -C "$DOT" rev-parse "$dot_ref:$path")" = "$blob"
done < "$SERIES"
while IFS=$'\t' read -r path _; do
    git -C "$DOT" show "$dot_ref:$path" | git -C "$DESKTOP" apply --index --check -
    git -C "$DOT" show "$dot_ref:$path" | git -C "$DESKTOP" apply --index -
done < "$SERIES"
git -C "$DESKTOP" diff --cached --check
~~~

Не фиксируйте изменения коммитом до запуска планировщика: он проверяет неизменный HEAD и ровно 35 заданных файлов.

## Один настоящий бинарник

В закреплённом [E81](https://github.com/Qweasd123tg/proteus-modules-dot/tree/a81646291072e75993b1b054ab6d345f3cb2c689/p4-session-cutover/e2d81-desktop-observed-fixture) используйте `build/build-plan.py` рядом с `build/desktop-source-pins.json`. Аргументы: `--checkout` (готовый worktree), `--fixture` (оригинальный приватный синтетический корень), `--target-dir` (существующий отдельный каталог сборки), `--manifest-sha256`, `--profile-sha256` и `--worker-sha256` из независимой сверки E77/E80. План ничего не компилирует и возвращает `cwd`, `argv` и проверенные переменные компиляции. Не подменяйте точный Core и worker другой сборкой с тем же номером версии.

С уже установленным Rust **1.100.0** и полным офлайн-кэшем из закреплённого Cargo.lock минимальная команда из корня Desktop (используйте среду, которую вернул план):

~~~bash
cargo +1.100.0 build --locked --offline --no-default-features \
  --features internal-synthetic-paired -p proteus-native --bin proteus-native --jobs 2
~~~

Переменные нужны во время компиляции: `CARGO_TARGET_DIR`, `CARGO_NET_OFFLINE=true`, `PROTEUS_E78_FIXTURE_MANIFEST_SHA256`, `PROTEUS_E80_WRITE_MANIFEST_SHA256` (оба равны проверенному хэшу манифеста), `PROTEUS_E79_CLOSED_PROFILE_SHA256` и `PROTEUS_E79_STORAGE_SHA256`. Результат — `debug/proteus-native` внутри указанного `CARGO_TARGET_DIR`. Для другой оригинальной fixture нужны её собственные пины и бинарник. Важна полная исходная копия с vendored GPUI и доступными офлайн Rust dependencies, включая Git-зависимость Contracts. Сама команда не собирает штатный набор Core/Modules, не устанавливает пакеты и не запускает окно.

Закреплённый [Linux README](https://github.com/Proteus-harness/Proteus-desktop/blob/abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10/README.md#сборка-на-linux) указывает компоненты линковки: xcb, xkbcommon (включая X11), fontconfig и freetype. По `--no-default-features` выключен Ghostty/Zig, **не** GPUI/WGPU. Node для упаковки, Forge, release и Portable здесь не нужны. При отсутствующем элементе кэша или линковки зафиксируйте точное сообщение; не подменяйте версии или feature набор наугад.

Для настоящего запуска подготовьте исходный E77 Core+worker и отдельный дисплей по опубликованному [E80 runbook](https://github.com/Qweasd123tg/proteus-modules-dot/blob/7e51a794883f3691e44ce58dcaabcf409b1f1d06/p4-session-cutover/e2d80-desktop-one-shot-window/fixture/README.md); для E81 передайте `PROTEUS_E81_TRACE=1` только в окружение проверенной синтетической пары. Два запуска одного бинарника в одном исходном корне: один с явной записью, второй без неё после полного выхода предыдущих процессов. Окно и его визуальная проверка, штатное завершение и физические снимки диска — отдельные наблюдения. Успешная компиляция не подтверждает ни один из них.
