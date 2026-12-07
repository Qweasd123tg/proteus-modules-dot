# Сборка Proteus без графики: два патча для проверки на своей машине

Этот комплект заменяет прежний [пакет для ручной сборки](../headless-source-handoff/). Он включает свежие проверенные правки по очередям P7 и настройкам P8. Не накладывайте его поверх отдельных патчей.

| Репозиторий | Чистый исходный коммит | Дерево после применения |
|---|---|---|
| Core | `b657bfd7cbf9f11ad3853893392ffa1afe95f492` | `a08def9163b5e82efbce95de0da8e745deb2f4c9` |
| Modules | `ecb475ea49769dac060123b209f2fa4f4916dc21` | `43cb54a16c1235235746fcfd50d53aa9f24cce72` |

Откройте отдельные Git worktree на этих коммитах. `CORE`, `MODULES` и `PATCHES` ниже — абсолютные пути к ним и этой папке:

```sh
test "$(git -C "$CORE" rev-parse HEAD)" = b657bfd7cbf9f11ad3853893392ffa1afe95f492
test "$(git -C "$MODULES" rev-parse HEAD)" = ecb475ea49769dac060123b209f2fa4f4916dc21
git -C "$CORE" apply --index --check "$PATCHES/0001-core-headless.patch"
git -C "$MODULES" apply --index --check "$PATCHES/0002-modules-headless.patch"
git -C "$CORE" apply --index "$PATCHES/0001-core-headless.patch"
git -C "$MODULES" apply --index "$PATCHES/0002-modules-headless.patch"
test "$(git -C "$CORE" write-tree)" = a08def9163b5e82efbce95de0da8e745deb2f4c9
test "$(git -C "$MODULES" write-tree)" = 43cb54a16c1235235746fcfd50d53aa9f24cce72
(cd "$CORE" && cargo build --locked -p proteus-core --bin proteus)
(cd "$MODULES" && cargo build --locked -p proteus-session-storage-module --bin proteus-session-storage-module)
```

Первый ручной сценарий: откройте пустой чат на тестовом профиле, поменяйте модель, режим или усилие, отправьте сообщение, закройте и откройте тот же чат. Настройки должны сохраниться. Открытие без первого сообщения не должно добавлять пустую запись в каталог. Не чередуйте старую и новую сборки на одной рабочей копии данных во время проверки.

Точный Core прошёл 388 тестов приложения и 76 координации с точным воркером Modules. Применение и откат обоих файлов проверены по Git-деревьям. Собран и проверен также отдельный нативный CLI Core: настройки нового чата через HTTP и stdio, первый ход и повторное открытие после выхода процесса; состояние тестового модуля; выбор ролей в одном Workflow; переподключение к истории с двумя вариантами воркера. [Точные результаты](verification.json). Desktop, установщик, выдача прав P5 и перенос исторического приватного воркера P6 сюда не входят.
