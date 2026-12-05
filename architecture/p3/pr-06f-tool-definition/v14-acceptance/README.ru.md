# 06f: проверка границы model/v14

Патч меняет только `crates/proteus-core/tests/model_process.rs`. Две проверки используют внешний Python-воркер:
- Для двух независимых экспортов он сверяет полный JSON описания инструмента с ожиданием, записанным отдельно от сериализатора. Среди полей есть таймаут, разрешение параллельного вызова и произвольные вложенные метаданные: ключ Pi и неизвестное расширение.
- Воркер описывает инструмент `web_search` для одной модели. Проверка сравнивает полное описание и переключает модели `small → large → small`: инструмент появляется только там, где объявлен, и не теряет метаданные.

**Выполнено:** обе проверки прошли нативно на запечатанном Core **05n** с реальным тестовым процессом и запретом сетевых сокетов. Это контроль до 06f, **не приёмка точной сборки 06f**. Сравнение JSON структурное, не побайтовое. Реальный Pi, провайдер и сам поиск не запускались. Результаты и ревизии в [baseline-proof.json](baseline-proof.json).

## Прогон на точной версии 06f

Нужны Git, Python 3, Rust 1.95.0 и локальный кэш зависимостей Cargo. На Linux x86-64 нужны также компоновщик lld и драйвер cc: точная конфигурация Core передаёт флаг `-fuse-ld=lld`. Возьмите отдельную копию Core с применённой серией до 06e либо 06f: команды проверяют точное дерево индекса, даже если патчи ещё не закоммичены. Modules для этих двух тестов не нужен. Прогон через Cargo ниже подготовлен, но ещё не выполнен.

```bash
set -euo pipefail
C="$(realpath /path/to/isolated-core)"
A="$(realpath /path/to/06f/v14-acceptance)"  # папка этого README
F="$A/../06f-core-tool-definition-ref.patch"
T="$A/06f-core-v14-tool-spec-acceptance.patch"
tree06e=de76e360a84d3ba5f73d9a539008a02c9cdceeb9
tree06f=837e54817286e546bbe3e9f9246d78c8970747d5
tree_with_test=fbd4b90cb7343ce40fe19be26c4d99699d08b6af

(cd "$A"; sha256sum -c SHA256SUMS)
git -C "$C" diff --quiet --exit-code
start="$(git -C "$C" write-tree)"
case "$start" in
  "$tree06e")
    printf '%s  %s\n' a052375f2fe09d9cff8d7d09b4599a3a2d316fb3ad95a1b65f0770162e58a7e8 "$F" | sha256sum -c -
    git -C "$C" apply --check --index --whitespace=error-all "$F"
    git -C "$C" apply --index --whitespace=error-all "$F"
    ;;
  "$tree06f") ;;
  *) printf 'Ожидалось дерево 06e или 06f, получено %s\n' "$start" >&2; exit 1 ;;
esac
test "$(git -C "$C" write-tree)" = "$tree06f"
git -C "$C" apply --check --index --whitespace=error-all "$T"
git -C "$C" apply --index --whitespace=error-all "$T"
test "$(git -C "$C" write-tree)" = "$tree_with_test"
git -C "$C" diff --quiet --exit-code
test "$(git -C "$C" hash-object crates/proteus-core/tests/fixtures/process_model.py)" = 223e9bc8303c6c687786459027f357dd7ed05839
test "$(git -C "$C" hash-object examples/modules/component_runtime.py)" = 32cc106bf49c82d652dacb2b4ff32f0d1b1c02f0

(
  cd "$C"
  export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
  cargo +1.95.0 test --locked --offline -p proteus-core --test model_process \
    arbitrary_model_exports_preserve_exact_canonical_request_stream_and_terminal -- --exact
  cargo +1.95.0 test --locked --offline -p proteus-core --test model_process \
    one_export_describes_and_shapes_distinct_models_and_hosted_tools -- --exact
)
```

Ожидается по `1 passed` в каждом вызове. `--offline` ограничивает Cargo, а сами тесты используют только локальный процесс. Чтобы снять только тестовый патч в этой рабочей копии, выполните `git -C "$C" apply -R --index "$T"` и проверьте `git -C "$C" write-tree`: должно вернуться `837e54817286e546bbe3e9f9246d78c8970747d5`.
