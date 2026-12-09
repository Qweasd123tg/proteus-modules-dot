# Desktop: нативная проверка выбора модели Codex

Проверил [кандидат](../candidates/desktop-codex-model-menu-action-projection.patch) (SHA-256 `139e31a1f931183efaf015e9dfda2cc9573dc1bad037d7db87b859ba2cfe61ae`) на Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` и Dot `d4f219f80a925c53f14881107ba6f57dc426eb19`. Дерево A `6b506ac9d72b1aef0b37cfa5f071136c30ef624b`, дерево B `5e42a2f4b3123d0870a6025653561be9ceafb7b8`. Cargo.lock неизменен (SHA-256 `8045bf1263a9776b9eb8abd362eefd46bc1de7b91ff1db008e6b64f557c84d7e`); патч проходит прямое и обратное применение.

Собрал штатный бинарник тестов Desktop с настройками по умолчанию, включая настоящий Ghostty VT. Команда: `cargo +1.100.1 test --locked --offline -j2 -p proteus-native --bin proteus-native --no-run --message-format=json`. Инкрементальная компиляция и отладочная информация отключены. Документированный `GHOSTTY_SOURCE_DIR` указывал на распакованный официальный архив, SHA-256 которого совпал с `GHOSTTY.lock`; прямой запрос из build script был отклонён соединением, но та же ссылка сработала через обычный HTTPS. [Входные версии и хеши](wave96-desktop-verified-inputs.json). Штатная сборка сгенерировала `libghostty-vt.a` (21 765 096 байт, SHA-256 `b2d7f85dbc6582a69b98ce2c4b52998e137598684933f97af4c9e097dd3983c2`).

| Точный селектор бинарника тестов | A | B |
|---|---|---|
| `ui::chat::codex::controls::tests::explicit_model_and_catalog_default_choose_the_first_matching_row` | прошёл | прошёл |
| `conversations::tests::removed_models_are_not_sent_and_unsupported_effort_uses_model_default` | прошёл | прошёл, включая новое утверждение об отсутствующем в каталоге значении |
| `conversations::tests::explicit_codex_selection_survives_restart_for_current_and_new_threads` | прошёл | прошёл |

SHA-256 тестовых ELF: A `c7d0600048556aae9d6b1e06a38f97976cd039b18bb5dddc59df00d5e1d262a8`, B `9f3f8416b3f01a3900ebe1c65cbeca8fc62e1f96174d961bbd47507c07bc144c`. В каждом варианте выполнялись только 3 целевых теста. Реальное меню и окно, графическую сессию, живой Codex и Portable не запускал. Проверка нативной сборки и трёх сценариев закрыта; отдельно остаётся проверка клика в окне с синтетическим Codex app-server и отдельным профилем.
