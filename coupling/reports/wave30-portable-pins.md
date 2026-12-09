# Proteus: интегрированные исходники и закреплённая Portable-сборка

## Итог

Четыре исходных дерева изменились, но Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` **по-прежнему закрепляет прежние Core, Modules и Extensions**. Если собрать штатный релиз **из этого Desktop-коммита**, он возьмёт новый Desktop и три прежних дерева. Это результат проверки исходников, не сведения о том, что уже было собрано, опубликовано или запущено.

| Компонент | Новая проверенная ревизия | Исходники для штатного релиза из этого Desktop | Изменившихся путей с Git blob против прежней базы |
|---|---|---|---:|
| Desktop | `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` | `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` | 79 |
| Core | `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` | `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | 39 |
| Modules | `34051698018278e1601defaf248d81fecbdf92c1` | `6b19a3db78afaacb778c90e023cb818f0a28f121` | 56 |
| Extensions | `9b9334bd89178befdd56abb57e3757fe5f511477` | `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | 34 |

## Проверенные пины

| Desktop-файл | Git blob | Относительно `aab8b2fb` |
|---|---|---|
| `repositories.json` | `2b8339874b14c6a46bab55ddb909c2d8f196e9ef` | без изменений |
| `Cargo.toml` | `bfd45cfa07cf41e132937a71c0a6fc6705fa422b` | без изменений |
| `Cargo.lock` | `66fe01343566cb1afcb7741f9208a36ebe223fb9` | без изменений |

Desktop по-прежнему линкует `proteus-contracts` из Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`: и `rev` в Cargo.toml, и фактически закреплённый Git commit в Cargo.lock совпадают. Даже в обновлённом Modules `34051698018278e1601defaf248d81fecbdf92c1` его Cargo.toml и Cargo.lock не изменились: все шесть Rust Git-зависимостей Core остались на `8b2ad89bfd2881168b308859c10cdf2757deb3cf`. Это независимые от выбора исходного checkout зависимости, поэтому указать свежий checkout и заменить Cargo-пины — не одно и то же. [Пины поставки](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/repositories.json), [пин Desktop](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/Cargo.toml#L7-L8), [пины Modules](https://github.com/Proteus-harness/Proteus-modules/blob/34051698018278e1601defaf248d81fecbdf92c1/Cargo.toml#L74-L80).

## Как отличаются способы сборки

- **Штатный релиз.** Workflow сначала запускает `release.py prepare`, который берёт ревизии из `repositories.json` и передаёт их checkout-пути в `GITHUB_ENV`. Затем `release.py check` сверяет чистоту и SHA; `portable.py --full` получает эти пути из окружения даже без флага `--pinned`. Сам push в main по этому workflow сборку релиза не запускает: триггеры — ручной запуск и push тега `v*`. [Workflow](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/.github/workflows/release.yml#L1-L12), [шаги релиза](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/.github/workflows/release.yml#L124-L144), [подготовка и проверки](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/scripts/release.py#L41-L100).
- **Локальная полная сборка.** Без `--pinned` приоритет у явных путей `PROTEUS_*_SOURCE`, затем у подходящих соседних checkout; при их отсутствии берутся те же три прежних пина. Поэтому локальная сборка может взять все четыре новых дерева, но не переписывает Cargo.lock. `--full --pinned` берёт три прежних дерева независимо от соседних checkout. Запуск без `--full` и без выбора компонентов пересобирает только Desktop и сохраняет остальные части из готовой базы. [Выбор источников](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/scripts/sources.py#L33-L63), [выбор компонентов](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/scripts/portable.py#L197-L228).
- **Уже готовая сборка.** Её надо отличать от checkout: смотреть `share/release-sources.json` внутри именно этой поставки и, для release-архива, сверять `SHA256SUMS` и связанные данные smoke. Версия Desktop всё ещё `0.1.0-alpha.3`, сама по себе она эти варианты не различает. Старые пины не доказывают несовместимость; они показывают, какие внешние изменения штатная сборка ещё не выбирает. [Запись происхождения](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/scripts/release_metadata.py#L165-L170), [сверка архива и происхождения](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/scripts/release.py#L188-L235).

Сверены точные Git blob SHA‑1 16 файлов и полные Git-деревья. Контекст Dot: `03946927efbb70d6e543ae88b1f9fd15b305bb24`. Ревизии не менялись; артефакты, установленный экземпляр, CI и запуск не проверялись.
