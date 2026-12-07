# Как собрать эксперимент 05c из чистых репозиториев

Это локальный эксперимент с типизированным вычислением без чата и с хранением результата в SQLite. **Desktop, Portable и пользовательский профиль не нужны.** Проверенный снимок пакета: `Qweasd123tg/proteus-modules-dot@2794e272d9ec784e76e440a99f89c4f131d6604c`. В `series.tsv` ровно 18 строк: репозиторий, SHA‑256 патча, Git tree после его применения, путь в снимке пакета. Остальные патчи из PR не накладывать.

**Требования:** Linux, Bash, Git, rustup с Rust/Cargo 1.95.0 (версия в `rust-toolchain.toml`), Python 3.11+, инструменты обычной нативной сборки проекта. Для чистого кэша Cargo нужен доступ к зависимостям. Выполнять из новой пустой рабочей папки, вне существующих проектов; скопировать в неё `series.tsv`. Ни одна команда ниже не использует существующие чаты. Публичные исходные репозитории не меняются.

### 1. Закрепить три снимка

```bash
set -euo pipefail
W="$(pwd -P)"
SERIES="$W/series.tsv"
DOT="$W/dot"; CORE="$W/core"; MODULES="$W/modules"
git clone --no-checkout https://github.com/Qweasd123tg/proteus-modules-dot.git "$DOT"
git -C "$DOT" fetch origin refs/pull/1926/head
git -C "$DOT" checkout --detach 2794e272d9ec784e76e440a99f89c4f131d6604c
git clone --no-checkout https://github.com/Proteus-harness/Proteus-core.git "$CORE"
git clone --no-checkout https://github.com/Proteus-harness/Proteus-modules.git "$MODULES"
git -C "$CORE" checkout --detach 339d1582ac9b197b5c83e000545daf628b0e1bef
git -C "$MODULES" checkout --detach d6375caeeb948e7da9d495f2fe224e7d500ad25c
apply_series() {
  local repo="$1" file="$2" mode="$3" area digest tree patch
  while IFS=$'\t' read -r area digest tree patch; do
    [[ "$area" == "$file" ]] || continue
    case "$mode:$patch" in
      start:*pr-05-local-aggregate/*|start:*pr-05-interrupt-and-receipt/*) continue ;;
      end:*pr-05-local-aggregate/*|end:*pr-05-interrupt-and-receipt/*) ;;
      end:*) continue ;;
    esac
    (cd "$DOT" && printf '%s  %s\n' "$digest" "$patch" | sha256sum -c -)
    git -C "$repo" -c user.name=LocalLab -c user.email=lab@localhost am --no-3way "$DOT/$patch"
    test "$(git -C "$repo" rev-parse 'HEAD^{tree}')" = "$tree"
  done < "$SERIES"
}
apply_series "$CORE" core start
apply_series "$MODULES" modules start
test "$(git -C "$CORE" rev-parse 'HEAD^{tree}')" = 1a049b81f5090d9183ea613db8f42399e701290e
test "$(git -C "$MODULES" rev-parse 'HEAD^{tree}')" = 910be8632d195cb580674f403204097650aee766
```

### 2. Собрать и сохранить воркер на **05a**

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

### 3. Собрать хост **05c**, затем проверить

```bash
apply_series "$CORE" core end
test "$(git -C "$CORE" rev-parse 'HEAD^{tree}')" = 6ddd836dd8ac1829ad4d864f170c5d97d6068a3c
(cd "$CORE" && cargo build --locked --target-dir "$W/target-core" -p proteus-core --features local-aggregate-lab --bin proteus-local-aggregate)
LAB="$W/target-core/debug/proteus-local-aggregate"
HS="$(sha256sum "$LAB" | cut -d' ' -f1)"
R="$(mktemp -d)"
"$LAB" --root "$R" --store-worker "$STORE" run --source demo --event first --implementation fold --values=5,-4,10,0
"$LAB" --root "$R" --store-worker "$STORE" show --source demo --event first
"$LAB" --root "$R" --store-worker "$STORE" run --source demo --event second --implementation sorted --values=5,-4,10,0
P2="$DOT/architecture/p2"
P="$(mktemp -d)"
python3 -B "$P2/pr-05-local-aggregate/verify-local.py" --host "$LAB" --store "$STORE" --host-sha256 "$HS" --store-sha256 "$SS" --output "$P/basic"
python3 -B "$P2/pr-05-interrupt-and-receipt/verify-native.py" --host "$LAB" --store "$STORE" --host-sha "$HS" --store-sha "$SS" --output "$P/interrupt"
printf '%s  %s\n' "$HS" "$LAB" "$SS" "$STORE" | sha256sum -c -
```

Ожидаемый результат для обеих реализаций: четыре числа, сумма 11, минимум −4, максимум 10. Для первого события отдельный процесс `show` возвращает ранее выданную квитанцию, для второго идентификатор другой. Фикстуры проверяют, в частности, повтор и потерю подтверждения; им нужны отдельные ещё **не созданные** пути вывода. Хеши локально собранных бинарников используются для контроля между прогонами: они не обязаны совпадать между компьютерами. Производительность Desktop этот эксперимент не измеряет.

**Проверка серии:** 18/18 опубликованных Git blob соответствуют данным patch-файлов; все контексты и итоговые деревья пересчитаны от двух исходных коммитов, без Cargo. В прошлых нативных прогонах 05c прошёл 27 команд основной фикстуры и три отдельных сценария прерывания/потери подтверждения. Этот новый порядок воспроизведения сам не заменяет повторной сборки на машине тестера.
