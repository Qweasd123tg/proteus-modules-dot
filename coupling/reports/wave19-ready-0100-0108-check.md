# Proteus: механическое применение #0100–#0108

Dot: `23a70f9611645c7199c3ca4175af0a2e83946727`. Содержимое предыдущих 95 файлов ready не менялось; сверены Git blob идентификаторы. На тонких копиях заново наложены 92 предыдущих патча, исторические #0001, #0004, #0005 исключены. Среди новых проверены только #0100–#0108.

- Desktop: `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366`
- Core: `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`
- Modules: `6b19a3db78afaacb778c90e023cb818f0a28f121`
- Extensions: `3b1141183d29c7ba24ef91b8a4daff7e73023c25`

**9/9 наложились в порядке номеров поверх 92, суммарно 101.** Без принудительного наложения. Для уже затронутых файлов сдвиг строк сам по себе конфликтом не считался.

| Патч | Чистый check → / ← | Наложился в серии | Точный откат сразу после | Обратный check в конце | Ранее изменённые пути |
|---|---|---|---|---|---|
| Desktop #0100 | да / нет | да | да | да | — |
| Desktop #0101 | да / нет | да | да | да | `src/ui/extensions/declarative/badge.rs` |
| Core #0102 | да / нет | да | да | да | `crates/proteus-core/src/app_server/http/sessions.rs` |
| Modules #0103 | нет / нет | да | да | да | `scripts/catalog.py`, `tests/test_catalog.py` |
| Extensions #0104 | нет / нет | да | да | да | `packages/usage/src/main.rs`, `packages/usage/src/report.rs` |
| Desktop #0105 | да / нет | да | да | да | — |
| Desktop #0106 | да / нет | да | да | да | `src/ui/extensions/declarative/view.rs` |
| Core #0107 | да / нет | да | да | да | — |
| Extensions #0108 | да / нет | да | да | да | `packages/quota/src/describe.rs`, `packages/quota/src/view.rs` |

## Предшественники

- #0103: чистый check — нет; после отдельного применения #0098 — да. Первичный отказ: `error: patch failed: scripts/catalog.py:80; error: scripts/catalog.py: patch does not apply`.
- #0104: чистый check — нет; после отдельного применения #0019 — да. Первичный отказ: `error: patch failed: packages/usage/src/main.rs:191; error: packages/usage/src/main.rs: patch does not apply; error: patch failed: packages/usage/src/report.rs:77; error: packages/usage/src/report.rs: patch does not apply`.

## Откат и ограничения

Для точного отката снимали изменения в обратном порядке и сверяли набор файлов, байты и режимы с базой из 92. Desktop: да, Core: да, Modules: да, Extensions: да.
Обратный check сам по себе не доказывает присутствие патча в main. Порядок и применимость не доказывают корректность интерфейсов и сборки.


Полные репозитории не собирались; тесты, GUI, установка, сеть, CI и публикация не запускались.
