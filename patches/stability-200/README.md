# Proteus Stability-200

**97 из 200 проверенных патчей.** Здесь файлы для ручного применения, не автоматические изменения исходных репозиториев.

1. Выберите исходный репозиторий из таблицы и сверьте базу.
2. Применяйте файлы из series/ по возрастанию номера в соответствующем checkout. Перед каждым применением запускайте `git apply --check`.
3. Для Android 0.2.3 используйте rebase/rebase-0013-android-ebf79c7.patch **вместо** оригинального #0013, не поверх него. Остальные Android-патчи не меняются.

| Имя в файле патча | Репозиторий-база | Коммит |
|---|---|---|
| core | Proteus-harness/Proteus-core | e3fe3ca4e91f1ab5b2805f1fb9e7707331b9465c |
| modules | Proteus-harness/Proteus-modules | 8485bf461f5a489d8b9291f62b01546534b86bf3 |
| desktop | Proteus-harness/Proteus-desktop | 58846fe930c6adc951ed21f48569986e8fc11f64 |
| extensions | Proteus-harness/Proteus-desktop-extensions | 40e883f88201b93fad5fd343e14f8eb701b1af00 |
| tui | Proteus-harness/Proteus-tui | a824ee81908783c5e9238e078c8f185341790253 |
| android | Proteus-harness/Proteus-android 0.2.3 | ebf79c7747e9f49359fb3deb1b954e3b4e898be1 |
| android, исторический #0013 | Proteus-harness/Proteus-android 0.2.2 | c1fea0fab181fd801a151e226ea8ffd70b88e804 |

Весь стек проверен на копиях затронутых файлов: применение вперёд, откат в обратном порядке, совпадение с исходными файлами. Не заменяет системную сборку или продуктовые замеры. [Рубеж 50](checkpoints/0050.md), [#0051–0054](checkpoints/0051-0054.md), [#0055–0058](checkpoints/0055-0058.md).

Следующие пачки: [0059-0062](checkpoints/0059-0062.md), [0063-0066](checkpoints/0063-0066.md), [0067-0070](checkpoints/0067-0070.md), [0071-0073](checkpoints/0071-0073.md), [0074-0079](checkpoints/0074-0079.md). Перед сборкой Portable после изменений SDK хуков см. [порядок согласования SDK и адаптера](checkpoints/0074-0079.md#ранее-выпущенные-изменения-sdk-хуков-проверка-совместимости).

[Патчи #0080–0084: память Python SDK, сборки, Pi и Mermaid](checkpoints/0080-0084.md).

[Патчи #0085–0088: откат установки, хуки и отмена](checkpoints/0085-0088.md).

[Патчи #0089–0092: упаковка, кодировка, кэш сборки и отмена чтений](checkpoints/0089-0092.md).

[Патчи #0093–0097: bundle, настройки, компакция и подготовка Core](checkpoints/0093-0097.md). При применении #47 и #76 в Desktop добавьте [синхронизацию двух тестовых двойников](fixups/0047-desktop-tui-test-byte-stdout.patch) после #76; она не меняет продукт и не входит в счёт.
