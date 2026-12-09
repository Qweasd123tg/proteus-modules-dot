# Proteus: проверка стека #0137–#0147

Dot `0ad26a30997140a6a1e677320a55e44f5d640d61`: Git blob всех предыдущих 132 ready совпал с прошлой фиксацией. Взяты копии сохранённого слоя 119 из Wave25 (SHA‑256 отчёта совпал), на них повторно наложены только #0127–#0136, чтобы получить 129. Более старый стек не прогонялся заново; исторические #0001/#0004/#0005 остаются вне него. Дополнительные пути сверены с точными закреплёнными Git-деревьями.

- Desktop: `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366`
- Core: `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`
- Modules: `6b19a3db78afaacb778c90e023cb818f0a28f121`
- Extensions: `3b1141183d29c7ba24ef91b8a4daff7e73023c25`

**11/11 применились прямым Git apply без принуждения поверх 129, итого 140/143 ready.**

| Патч | На чистой базе: прямой / обратный check | Применился поверх 129 | Точный обратный ход сразу | Обратный check в конце | Пути, уже отличавшиеся от чистых |
|---|---|---|---|---|---|
| Desktop #0137 | да / нет | да | да | да | — |
| Desktop #0138 | да / нет | да | да | да | — |
| Core #0139 | нет / нет | да | да | да | `crates/proteus-core/src/app_server/config_builder/plugins.rs` |
| Modules #0140 | да / нет | да | да | да | — |
| Extensions #0141 | нет / нет | да | да | да | `packages/git/src/main.rs`, `packages/git/src/tests.rs` |
| Desktop #0142 | да / нет | да | да | да | `src/ui/settings/models.rs` |
| Desktop #0143 | да / нет | да | да | да | — |
| Core #0144 | да / нет | да | да | да | — |
| Modules #0145 | да / нет | да | да | да | `hook/tool-selection-hook/src/config_schema.rs` |
| Extensions #0146 | да / нет | да | да | да | `packages/context/src/main.rs` |
| Desktop #0147 | да / нет | да | да | да | — |

## Предшественники

- #0139: чистая база — нет; настоящее применение после одного #0046 — да. Чистая база: `error: patch failed: crates/proteus-core/src/app_server/config_builder/plugins.rs:90; error: crates/proteus-core/src/app_server/config_builder/plugins.rs: patch does not apply`.
- #0141: чистая база — нет; настоящее применение после одного #0066 — да. Чистая база: `error: patch failed: packages/git/src/main.rs:83; error: packages/git/src/main.rs: patch does not apply; error: patch failed: packages/git/src/tests.rs:40; error: packages/git/src/tests.rs: patch does not apply`.
- #0145: чистая база — да; настоящее применение после одного #0082 — да.

После снятия новых применённых патчей в обратном порядке набор файлов, байты и режимы совпали со слоем 129: Desktop: да, Core: да, Modules: да, Extensions: да.
Проверка относится к наложению и откату исходников. Сборку, тесты, приложение и CI не запускали; публикации не было.
