# Android: совместимость с обновлением upstream

Серия #1–#102 проверена относительно исторической базы `16fd41c1bdb9ae2af21cb89e1883adb0833d3426`. Новый Android main `fc33bc0bdf1294cb12730a89c0c55488567a6e20` на один коммит впереди и меняет 18 файлов.

Из 18 ранее опубликованных Android-патчей **13 применяются и точно откатываются по отдельности** на новом main. **Пять не применяются без адаптации:** #20, #44, #54, #67, #73. При попытке применить всю Android-серию по порядку первый стоп — #20. Это не проверка совместимости оставшихся 13 вместе.

- #20 и #67: изменились декодеры состояния и истории. При переносе нужно сохранить разбиение страниц, курсор и проверки повторов, а не заменять их исторической версией.
- #44: конфликт в месте добавления теста; основной код проекции черновиков проходит отдельно.
- #54: после добавления запроса истории изменился контекст общей обёртки запросов.
- #73: новое обновление отменяет загрузку истории до проверки состояния соединения; при переносе этот порядок надо сохранить.

```text
0004-android-markdown-resume-open-fence.patch OK individual exact reverse
0010-android-single-model-admission.patch OK individual exact reverse
0014-android-tool-chain-header-one-scan.patch OK individual exact reverse
0020-android-protocol-unique-decode.patch BLOCKED Protocol.kt:369
0027-android-reuse-project-scope-iterator.patch OK individual exact reverse
0032-android-session-header-one-pass.patch OK individual exact reverse
0039-android-photo-budget-one-scan.patch OK individual exact reverse
0044-android-draft-file-projection.patch BLOCKED ClientSessionTest.kt:27
0050-android-single-directory-poll.patch OK individual exact reverse
0054-android-share-chat-request-envelope.patch BLOCKED Protocol.kt:149
0061-android-share-iroh-unary-exchange.patch OK individual exact reverse
0067-android-one-chat-reply-admission.patch BLOCKED Protocol.kt:348
0073-android-share-model-options-read-invalidation.patch BLOCKED ClientSession.kt:446
0077-android-unify-tool-status-aliases.patch OK individual exact reverse
0083-android-share-conversation-time-formatters.patch OK individual exact reverse
0089-android-share-remote-pairing-revocation.patch OK individual exact reverse
0092-android-share-project-folder-visit-admission.patch OK individual exact reverse
0097-android-track-recent-preview-budget-on-mutation.patch OK individual exact reverse
```

APK и живые клиенты на этой базе не запускались. Исторические патчи и исходный Android main не изменены.
