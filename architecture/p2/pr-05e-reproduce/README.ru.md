# Как попробовать 05e: журнал из двух записей

Это запуск на **пустых временных данных**, не обновление Desktop и не миграция чатов. Нужны Linux, Git, Python 3.11+, Rust/Cargo 1.95.0 и зависимости нативной сборки Proteus.

## 1. Собрать исходники в отдельной папке

Скопируйте `apply-series.py`, `series.tsv` и `prepare_cargo_05e.py` из этой папки на диск. Команды ниже предполагают, что переменная `KIT` указывает на этот каталог.

```bash
set -euo pipefail
KIT="$(cd /path/to/pr-05e-reproduce && pwd -P)"
W="$(mktemp -d)"
git clone --no-checkout https://github.com/Qweasd123tg/proteus-modules-dot.git "$W/dot"
git -C "$W/dot" fetch origin refs/pull/1926/head
git clone --no-checkout https://github.com/Proteus-harness/Proteus-core.git "$W/core"
git clone --no-checkout https://github.com/Proteus-harness/Proteus-modules.git "$W/modules"
git -C "$W/core" checkout --detach 339d1582ac9b197b5c83e000545daf628b0e1bef
git -C "$W/modules" checkout --detach d6375caeeb948e7da9d495f2fe224e7d500ad25c
python3 -B "$KIT/apply-series.py" --dot "$W/dot" --core "$W/core" --modules "$W/modules" --apply
python3 -B "$KIT/prepare_cargo_05e.py" --scratch "$W" --apply
```

Скрипты проверяют 39 рабочих патчей с точного снимка `fd6fdc0f72a286d868f76f49e38a1851de6c32a6`, промежуточное дерево после каждого шага и обратимость. Итог: Core `656e5d2c9fd5b7b257c8c1bfc3e455175241d364`, Modules `d22805f5d4bae74b2592d74875f4b9ec927e8d73`. Патчи 0008, 0010 и другие необязательные тестовые слои не входят. Второй скрипт меняет только шесть ссылок в **локальном** Modules Cargo.toml на проверенный Core; внешний репозиторий и исходный Cargo.lock не публикуются. Ни один скрипт не запускает Cargo сам. Без `--apply` каждый выполняет только проверку, а не правку рабочей копии.

## 2. Собрать согласованную пару

```bash
(
  cd "$W/modules"
  export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"
  cargo +1.95.0 metadata --offline --format-version 1 \
    --features proteus-session-storage-module/private-record-store > "$W/modules-metadata.json"
  python3 -B "$KIT/prepare_cargo_05e.py" --scratch "$W" --verify-metadata "$W/modules-metadata.json"
  cargo +1.95.0 build --locked --offline -p proteus-session-storage-module --features private-record-store
)
(
  cd "$W/core"
  export CARGO_TARGET_DIR="$W/target-core" CARGO_BUILD_BUILD_DIR="$W/target-core"
  cargo +1.95.0 build --locked --offline -p proteus-core --features local-aggregate-lab --bin proteus-local-aggregate
)
LAB="$W/target-core/debug/proteus-local-aggregate"
STORE="$W/target-modules/debug/proteus-session-storage-module"
HS="$(sha256sum "$LAB" | cut -d' ' -f1)"
SS="$(sha256sum "$STORE" | cut -d' ' -f1)"
```

`metadata` один раз обновляет локальный Modules Cargo.lock после 6 переадресаций. Офлайн-команды требуют заранее заполненного кэша зависимостей. На стенде стандартный офлайн-кэш оказался неполон (`serde` не найден): эти Cargo-команды на нём не дошли до сборки. При доступе к crates.io их можно выполнить без `--offline` в той же временной папке, сохраняя `--locked` на шаге сборки после проверки metadata. Реальные бинарники для опубликованных испытаний собраны отдельно прямым Rust 1.95 с зафиксированными зависимостями.

**Не смешивайте бинарники.** Проверка на старом воркере показала, что несовместимый первый `run` может занять имя события пустой резервацией. После этого даже правильная пара не будет автоматически повторять работу с этим идентификатором. Для проверки используйте свежий временный корень и оба бинарника из шагов выше, а не системный ярлык и не старый воркер.

## 3. Сначала проверить пару, потом запускать опыт

```bash
# До первого своего события проверить, что файлы не подменились:
printf '%s  %s\n' "$HS" "$LAB" "$SS" "$STORE" | sha256sum --check --status
PROOF=architecture/p2/pr-05e-two-fact-execution-log
for script in process_gate.py concurrent_gate.py; do
  git -C "$W/dot" show "fd6fdc0f72a286d868f76f49e38a1851de6c32a6:$PROOF/$script" > "$W/$script"
  python3 -B "$W/$script" --host "$LAB" --host-sha "$HS" --store "$STORE" --store-sha "$SS"
done

# Теперь попробовать отдельное пустое событие в каждом формате:
for fmt in sqlite-execution-log jsonl-execution-log; do
  J="$(mktemp -d "$W/$fmt.XXXXXXXX")"
  "$LAB" --root "$J" --store-worker "$STORE" --store-format "$fmt" \
    run --source demo --event first --implementation sorted --values=5,-4,10,0
  "$LAB" --root "$J" --store-worker "$STORE" --store-format "$fmt" \
    show --source demo --event first
done
```

Ожидание: четыре числа, сумма 11, минимум −4, максимум 10; `show` возвращает ту же квитанцию с номером 2. Без явного значения `--store-format` остаётся старый режим. Свежий корень на каждый формат обязателен. Проверка по SHA сверяет именно файлы вашей пары, а совместную работу Core и воркера проверяет первый скрипт на своих временных данных. Хеши локальных бинарников могут отличаться от стенда из-за профиля сборки; они нужны, чтобы не подменить проверяемую пару незаметно.

Проверил все 39 файлов по GitHub, SHA-256 и полученному Git blob, строгий порядок и откат по Git-деревьям, а также применение к двум отдельным рабочим копиям. Повторная попытка наложить серию на уже изменённые деревья отвергнута. Локальная перенастройка сохранила все остальные файлы. Это не проверка Portable, Desktop или обновления на месте.
