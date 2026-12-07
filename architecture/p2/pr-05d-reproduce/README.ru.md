# Как собрать и проверить 05d из чистых репозиториев

Эксперимент: без чата, модели и Desktop посчитать результат и после перезапуска получить ту же квитанцию из SQLite либо JSONL. Это не миграция истории и не переключение хранилища существующих чатов. В файле `series.tsv` 25 строк: 11 Core и 14 Modules, для каждой указаны SHA‑256 патча, дерево после применения и путь в снимке PR #1926. Используйте именно этот порядок, не все патчи PR подряд.

**Требования:** Linux, Bash, Git, rustup с Rust/Cargo 1.95.0 (версия в `rust-toolchain.toml`), Python 3.11+, инструменты обычной нативной сборки проекта. Для чистого кэша Cargo нужен доступ к зависимостям. Выполнять из новой пустой рабочей папки, вне существующих проектов; скопировать в неё `series.tsv`. Ни одна команда ниже не использует существующие чаты. Публичные исходные репозитории не меняются.

### 1. Закрепить три снимка

```bash
set -euo pipefail
W="$(pwd -P)"
SERIES="$W/series.tsv"
DOT="$W/dot"; CORE="$W/core"; MODULES="$W/modules"
git clone --no-checkout https://github.com/Qweasd123tg/proteus-modules-dot.git "$DOT"
git -C "$DOT" fetch origin refs/pull/1926/head
git -C "$DOT" checkout --detach 0bffee4ccb971f7fd6bebe4ceceb006effa0c9f1
git clone --no-checkout https://github.com/Proteus-harness/Proteus-core.git "$CORE"
git clone --no-checkout https://github.com/Proteus-harness/Proteus-modules.git "$MODULES"
git -C "$CORE" checkout --detach 339d1582ac9b197b5c83e000545daf628b0e1bef
git -C "$MODULES" checkout --detach d6375caeeb948e7da9d495f2fe224e7d500ad25c
apply_series() {
  local repo="$1" component="$2" area digest tree patch
  local count=0
  while IFS=$'\t' read -r area digest tree patch; do
    [[ "$area" == "$component" ]] || continue
    (cd "$DOT" && printf '%s  %s\n' "$digest" "$patch" | sha256sum -c -)
    git -C "$repo" apply --index --check "$DOT/$patch"
    git -C "$repo" apply --index "$DOT/$patch"
    test "$(git -C "$repo" write-tree)" = "$tree"
    count=$((count+1))
  done < "$SERIES"
  test "$count" -eq "$3"
}
apply_series "$CORE" core 11
apply_series "$MODULES" modules 14
test "$(git -C "$CORE" write-tree)" = dcb501de282aab8ea3baa6917fa6b745953cca7e
test "$(git -C "$MODULES" write-tree)" = b312a956375a74cd17abb2e8382b757c4ede5558
```

Используем `git apply --index`, а не `git am`: серия содержит и почтовые патчи, и обычные diff. Проверка сверяет именно итоговые файлы и режимы, а не автора и дату временного коммита.

### 2. Собрать обе окончательные версии, не промежуточную SQLite-сборку

В исходном Modules шесть зависимостей по-прежнему указывают на старый опубликованный Core. Следующий шаг меняет их **только во вновь созданной локальной копии**. Параметр SDK `default-features = false` сохраняется. Запись локальной версии Cargo.lock ожидаема; `Cargo.toml` и `Cargo.lock` из этой копии не коммитить.

```bash
python3 - "$CORE" "$MODULES" <<'PY'
from pathlib import Path
import json, sys
core, mods = map(Path, sys.argv[1:])
manifest = mods / "Cargo.toml"
text = manifest.read_text()
pin = 'git = "https://github.com/Proteus-harness/Proteus-core.git", rev = "63f8571997f0b1525826fe1223a58b457f1d8218"'
names = ("proteus-session-semantics","proteus-module-sdk","proteus-contracts","proteus-module-protocol","proteus-process-host","proteus-core")
for name in names:
    clause = name + " = { " + pin
    assert text.count(clause) == 1, name
    path = core / "crates" / name
    assert (path / "Cargo.toml").is_file()
    text = text.replace(clause, name + ' = { path = ' + json.dumps(str(path), ensure_ascii=False))
manifest.write_text(text)
PY
(cd "$MODULES" && cargo metadata --format-version 1 > "$W/modules-metadata.json")
python3 - "$W/modules-metadata.json" "$CORE" <<'PY'
import json,sys
from pathlib import Path
rows=json.load(open(sys.argv[1]))["packages"]
names="proteus-session-semantics proteus-module-sdk proteus-contracts proteus-module-protocol proteus-process-host proteus-core proteus-kernel-contracts".split()
for n in names:
    actual=[Path(r["manifest_path"]).resolve() for r in rows if r["name"]==n]
    assert actual==[(Path(sys.argv[2])/"crates"/n/"Cargo.toml").resolve()],(n,actual)
PY
(cd "$MODULES" && cargo build --locked --target-dir "$W/target-modules" -p proteus-session-storage-module --features private-record-store)
STORE="$W/target-modules/debug/proteus-session-storage-module"
SS="$(sha256sum "$STORE" | cut -d' ' -f1)"
```

### 3. Собрать хост и проверить отдельные процессы

```bash
(cd "$CORE" && cargo build --locked --target-dir "$W/target-core" -p proteus-core --features local-aggregate-lab --bin proteus-local-aggregate)
LAB="$W/target-core/debug/proteus-local-aggregate"
HS="$(sha256sum "$LAB" | cut -d' ' -f1)"
J="$(mktemp -d)"
"$LAB" --root "$J" --store-worker "$STORE" --store-format jsonl run --source demo --event first --implementation sorted --values=5,-4,10,0
"$LAB" --root "$J" --store-worker "$STORE" --store-format jsonl show --source demo --event first
CHECK="$DOT/architecture/p2/pr-05-jsonl-program/dual_accept.py"
printf '%s  %s\n' 3e56a84597473e7f06c7232171c5407e3646d78b892f33a961afdb3615e97561 "$CHECK" | sha256sum -c -
python3 -B "$CHECK" --host "$LAB" --host-sha "$HS" --store "$STORE" --store-sha "$SS"
```

Ожидание: четыре числа, сумма 11, минимум −4, максимум 10; `show` читает сохранённый результат. Без `--store-format` используется SQLite. Для сравнения независимых хранилищ используйте отдельные новые пустые корни, а не каталог пользовательского профиля. Хеши локальных бинарников нужны для проверки, что между запусками не подменили файл; у разных сборок они могут отличаться.

**Что проверено.** У 25/25 файлов опубликованного снимка сверены SHA‑256 и Git blob ID. Все патчи наложены в индекс Git от двух указанных upstream-коммитов с проверкой каждого промежуточного дерева; в обратном порядке восстановлены оба исходных дерева (см. `series-proof.json`). Отдельный нативный прогон этапа прошёл 20 команд с настоящими процессами, включая потерю ответа уже после записи, повтор, восстановление и отказ при несовпадающем формате; 141 профильный тест прошёл, один был помечен ignored. Эти прогоны использовали собранные напрямую Rust-бинарники и закреплённые библиотеки. Чистая Cargo-сборка по рецепту выше, весь Portable и Desktop в этой проверке **не запускались**; ускорение и снижение ОЗУ не заявляются.
