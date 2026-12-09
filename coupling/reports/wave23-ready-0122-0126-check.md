# Proteus: проверка стека #0122–#0126

Dot `ca639aa025b58fd20b83689066000bf2a6e823c9`: Git blob всех предыдущих 117 ready совпал с прошлой фиксацией. Взяты копии сохранённого слоя 109 из Wave22 (SHA‑256 отчёта совпал), на них повторно наложены только #0117–#0121, чтобы получить 114. Более старый стек не прогонялся заново; исторические #0001/#0004/#0005 остаются вне него. Дополнительные пути сверены с точными закреплёнными Git-деревьями.

- Desktop: `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366`
- Core: `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`
- Modules: `6b19a3db78afaacb778c90e023cb818f0a28f121`
- Extensions: `3b1141183d29c7ba24ef91b8a4daff7e73023c25`

**5/5 применились прямым Git apply без принуждения поверх 114, итого 119/122 ready.**

| Патч | На чистой базе: прямой / обратный check | Применился поверх 114 | Точный обратный ход сразу | Обратный check в конце | Пути, уже отличавшиеся от чистых |
|---|---|---|---|---|---|
| Desktop #0122 | нет / нет | да | да | да | `src/ui/settings/configurations.rs` |
| Desktop #0123 | да / нет | да | да | да | — |
| Modules #0124 | да / нет | да | да | да | — |
| Extensions #0125 | да / нет | да | да | да | — |
| Core #0126 | нет / нет | да | да | да | `crates/proteus-core/src/app_server/config_builder/plugins.rs`, `crates/proteus-core/src/app_server/config_summary.rs`, `crates/proteus-core/src/main.rs` |

## Предшественники

- #0122: чистая база — нет; настоящее применение после одного #0100 — да. Чистая база: `error: patch failed: src/ui/settings/configurations.rs:56; error: src/ui/settings/configurations.rs: patch does not apply`.
- #0126: чистая база — нет; настоящее применение после одного #0046 — да. Чистая база: `error: patch failed: crates/proteus-core/src/app_server/config_builder/plugins.rs:8; error: crates/proteus-core/src/app_server/config_builder/plugins.rs: patch does not apply`.

После снятия новых применённых патчей в обратном порядке набор файлов, байты и режимы совпали со слоем 114: Desktop: да, Core: да, Modules: да, Extensions: да.
Проверка относится к наложению и откату исходников. Сборку, тесты, приложение и CI не запускали; публикации не было.
