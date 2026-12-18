# Android: перенос 19 ранее выпущенных патчей на fc33bc0

Это порт, не 19 новых изменений. Исходные патчи и базовые репозитории не изменены. База Android: `fc33bc0bdf1294cb12730a89c0c55488567a6e20` (tree `22e3b84564a7634eb2b64bb971cf49a1b5734367`). Ожидаемое итоговое дерево: `34cd6a365e7b22c76e02aeb0ab91bd7cfe3009e3`.

Пакет: `android-fc33bc0-all-19.patch` (единый binary-safe diff). Не накладывать одновременно единый пакет и файлы из упорядоченной серии. Из чистой копии с проверенным SHA:

```sh
git apply --check --whitespace=error android-fc33bc0-all-19.patch
git apply --index --whitespace=error android-fc33bc0-all-19.patch
git write-tree
```

Для проверки обратимости применить `git apply --index -R android-fc33bc0-all-19.patch` до любых других правок и сверить `git write-tree` с исходным деревом.

## Порядок применения и адаптации

- **#4** `0004-android-markdown-resume-open-fence.patch`: Исходный патч без изменений.
- **#10** `0010-android-single-model-admission.patch`: Исходный патч без изменений.
- **#14** `0014-android-tool-chain-header-one-scan.patch`: Исходный патч без изменений.
- **#20** `0020-android-protocol-unique-decode.patch`: Перенесена проверка уникальности запросов в новый state; декодер сообщений и проверки страниц истории оставлены из upstream.
- **#27** `0027-android-reuse-project-scope-iterator.patch`: Исходный патч без изменений.
- **#32** `0032-android-session-header-one-pass.patch`: Исходный патч без изменений.
- **#39** `0039-android-photo-budget-one-scan.patch`: Исходный патч без изменений.
- **#44** `0044-android-draft-file-projection.patch`: Тест про неизменную проекцию вложений перенесён ниже новых тестов фонового сервиса и истории; производственные фрагменты без изменений.
- **#50** `0050-android-single-directory-poll.patch`: Исходный патч без изменений.
- **#54** `0054-android-share-chat-request-envelope.patch`: Смена конструктора watch перенесена ниже нового Request.history; формат history и курсор оставлены без изменений.
- **#61** `0061-android-share-iroh-unary-exchange.patch`: Исходный патч без изменений.
- **#67** `0067-android-one-chat-reply-admission.patch`: Общая проверка типа/ID подключена к обновлённому state; декодирование истории и привязка курсора остались из upstream.
- **#73** `0073-android-share-model-options-read-invalidation.patch`: Общий сброс настроек адаптирован к refresh с отдельной отменой historyJob; отмена истории осталась перед проверкой online.
- **#77** `0077-android-unify-tool-status-aliases.patch`: Исходный патч без изменений.
- **#83** `0083-android-share-conversation-time-formatters.patch`: Исходный патч без изменений.
- **#89** `0089-android-share-remote-pairing-revocation.patch`: Исходный патч без изменений.
- **#92** `0092-android-share-project-folder-visit-admission.patch`: Исходный патч без изменений.
- **#97** `0097-android-track-recent-preview-budget-on-mutation.patch`: Исходный патч без изменений.
- **#107** `0107-android-reuse-immutable-photo-stroke-budget.patch`: Исходный патч без изменений.

Ничего не исключено. Сервис фоновой связи, правила уведомлений, модель истории и схема курсоров не изменены портом.

SHA‑256 пакета: `715478f18914f20053842c575e759bf4ebd439dc038696c8b67056c20841aa19`; размер: 61358 байт.

## Проверки

- Независимый индекс Git: все 19 патчей применились в указанном порядке. На каждом шаге проверено ожидаемое дерево, затем все 19 шагов откатились точно. Единый пакет отдельно дал то же итоговое дерево и вернул исходное при обратном применении.
- Kotlin/JVM: 110/110 тестов на исходном `fc33bc0`, 117/117 после порта. Группы: ClientSession, Protocol, BackgroundStatus, FileUpload, PhotoGeometry, Directory, FolderNavigation, MarkdownParser, ThreadPresentation. Тесты включали удержание соединения фоновым владельцем, очистку/переходы истории и приватность состояния уведомлений. Для presentation использован JVM-адаптер настроек без Android UI.
- В 7 200 сравнениях декодеры состояния и истории дали побайтно одинаковые результаты, включая неверный курсор, повторяющиеся ID, неверный чат, старую страницу и лимит сообщений. Совпала и сериализация запроса history. SHA‑256 трассы: `e5d2961f1f301250aaf74204a0d7462f344cfb68ceafd7ee31ef1f280f3e0d0b`.

APK, Compose, реальный JNI, системный сервис на Android и сквозное соединение с Desktop не запускались. Порт не включает собственных изменений исходного проекта.
