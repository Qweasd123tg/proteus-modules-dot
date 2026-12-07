# Воспроизведение проверенного Core из чистого исходного коммита

Это два **текстовых Git-патча**, не бинарная сборка и не второй репозиторий Core. Первый переносит чистый upstream Core к точному состоянию базы, использованному для проверок. Второй сворачивает опубликованные правки Core в один эквивалентный патч. Не применяйте его повторно поверх отдельных патчей.

Начальная точка: [Core 5e41a387](https://github.com/Proteus-harness/Proteus-core/commit/5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b), дерево `62e25def59401c98bb742e0b6dce993c1d4c6052`. Работайте в отдельной чистой рабочей копии Core. Положите оба файла патчей вне её.

```sh
test "$(git rev-parse HEAD)" = 5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b &&
test -z "$(git status --porcelain)" &&
git apply --index /absolute/path/0000-staged-core-baseline.patch &&
test "$(git write-tree)" = 3150a71a29cd39a7801f69f047d3d2e2c31fd53c &&
git apply --index /absolute/path/0001-verified-core-changes.patch &&
test "$(git write-tree)" = be97b2d7444449c40cf0aee8de2aaa33bad0b887
```

Я проверил обе команды применения и обратное применение в изолированном Git-индексе: конечное дерево побайтно совпадает с [проверенной сборкой CLI и пула](../p5-p8-cli-followup-2026-12-07/inputs.json), откат возвращает исходное дерево. Для отката собственной чистой копии примените те же патчи в обратном порядке с `git apply --reverse --index`; не используйте это при дополнительных незакоммиченных правках.

| Файл | SHA-256 |
|---|---|
| `0000-staged-core-baseline.patch` | `bf53c04b9f692ee515dd64dc6b45eecffb8e1d605fdad4de08a9d298100087a0` |
| `0001-verified-core-changes.patch` | `3686c2d390ecb906b812b218de1704d4b2d8734df9e33d3c51cc5639765fda20` |

Этот комплект фиксирует **исходники Core**, не полный Portable. Внешние тестовые модули и их SHA указаны в квитанциях. Сборка Desktop с этим Core должна согласовать закреплённые ревизии Core, Modules, Extensions и зависимости Desktop. Полная приёмка P9 остаётся открыта. Изменения после дерева `be97b2d7` в комплект не входят.
