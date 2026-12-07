# Два патча для проверенной сборки без графики

Этот комплект сводит уже опубликованные изменения Core и Modules в **два патча от чистых исходников**. Не накладывайте его поверх отдельных серий. Это не Portable, не установка Desktop и не завершение этапов P5–P9.

| Репозиторий | Исходный коммит | Ожидаемое дерево после применения |
|---|---|---|
| Proteus Core | `b657bfd7cbf9f11ad3853893392ffa1afe95f492` | `5485cc12fc85f5ecce587a8a88c35e4ec6f1c700` |
| Proteus Modules | `ecb475ea49769dac060123b209f2fa4f4916dc21` | `43cb54a16c1235235746fcfd50d53aa9f24cce72` |

Применяйте в отдельных чистых worktree:

```sh
git -C "$CORE" apply --index --check "$PATCHES/0001-core-headless.patch"
git -C "$MODULES" apply --index --check "$PATCHES/0002-modules-headless.patch"
git -C "$CORE" apply --index "$PATCHES/0001-core-headless.patch"
git -C "$MODULES" apply --index "$PATCHES/0002-modules-headless.patch"
git -C "$CORE" write-tree
git -C "$MODULES" write-tree
```

Контрольные суммы обоих деревьев должны совпасть с таблицей. Временные индексы проверены прямым и обратным применением. Исходные Cargo.lock и закреплённый Git SDK не меняются. Собирайте в каждом репозитории штатно: `cargo build --locked -p proteus-core --bin proteus` и `cargo build --locked -p proteus-session-storage-module --bin proteus-session-storage-module`.

На этой точной паре бинарников прошли семь сценариев внешнего состояния, оба порядка дочерних задач и холодное открытие истории по реальному локальному HTTP с переподключением (включая контроль со штатным, неизменённым воркером). [HTTP и stdio](../../p8-applications/pr17-shared-settings-replies/) вернули одинаковые девять ответов до и после унификации настроек. [Точные двоичные и исходные файлы](verification.json) фиксируются контрольными суммами; бинарники здесь не публикуются.

Desktop, его графика и полный пакет расширений в этом прогоне не собирались. Нельзя брать этот комплект как подтверждение совместимости графической поставки или основание для удаления старых переходников.
