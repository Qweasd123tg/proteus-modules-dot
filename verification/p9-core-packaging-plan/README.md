# Локальная сборка с последними четырьмя патчами Core

[Шаги 9–12](../p9-core-tail/) меняют **Core**, а не Desktop или Modules. Обычный вызов `portable.py` перестраивает только Desktop и оставляет старый Core, даже если рядом уже лежит checkout с патчами.

Проверено на скриптах Desktop [`85bfbe76`](https://github.com/Proteus-harness/Proteus-desktop/tree/85bfbe765abe8c43f08b4ad76935e7a767fe5012); Git blob `scripts/portable.py` — `611f0a4edd71dff838800871357ea200df30f0ca`. Вызвали настоящий `portable.main`, запретив сборку, чтение базы, блокировку, упаковку и публикацию:

| Вызов | Что планирует собрать |
|---|---|
| `portable.py --plan` | Только Desktop. Core, Modules и Extensions берёт из базы. |
| `portable.py --components core --plan` | Только Core. Остальные компоненты берёт из базы. |
| `portable.py --reuse-binaries --plan` | Ничего. Все компоненты берёт из базы. |

Во всех трёх случаях явный `--base` меняет вход, **не** каталог назначения `build/Proteus` текущего Desktop. Сам `--plan` не проверяет, какая версия Core будет собрана, и не проверяет готовую базу. Отдельно штатные `sources.resolve` и `release_metadata.source_record` приняли и чистый, и изменённый checkout через `PROTEUS_HARNESS_SOURCE`: коммит в записи был одинаковый, менялось поле `dirty`. Поэтому один SHA исходного коммита не подтверждает наличие патчей.

## Перед локальной пересборкой

1. Примените все [основные восемь шагов](../current-architecture-runbook/) и [четыре последних патча](../p9-core-tail/) в отдельных рабочих копиях. Зафиксируйте результат Core **локальным** коммитом. Нужен чистый checkout, у которого `git rev-parse 'HEAD^{tree}'` выдаёт `e2238326a4cbc999e36ff13827a438022bdc7c8b`. Это SHA **дерева**, не коммита, и не строка `--version`.
2. Повторите локальную проверку. Драйвер сверяет десять входных файлов и показывает выбранные компоненты, а при наличии `--core` дополнительно проверяет нужное зафиксированное дерево и чистоту checkout. Без `--core` проверяется только план.

   ```sh
   python3 -I -B check.py --desktop /path/to/pinned/desktop --core /path/to/patched/core
   ```

   На стенде план без `--core` и проверка чистого локального коммита с нужным деревом прошли. Драйвер отдельно отказал исходному Core без патчей, checkout с незакоммиченными изменениями и копии с изменённым `portable.py`.

3. Когда будете собирать, из отдельной тестовой копии Desktop с подходящей готовой базой (в том числе с нужным Modules из первых восьми шагов) выберите только Core:

   ```sh
   export PROTEUS_HARNESS_SOURCE=/path/to/patched/core
   python3 scripts/portable.py --components core --base /path/to/test-base --plan
   python3 scripts/portable.py --components core --base /path/to/test-base --no-archive
   ```

   Вторая команда заменит `build/Proteus` в **этой копии Desktop**. Не запускайте её из рабочей установки. Сборку и совместимость оставленных компонентов этот сухой прогон не проверяет. Полноценный Portable, запуск приложения, GUI, CI и релиз не проверены; данная инструкция не закрывает PR‑22.
