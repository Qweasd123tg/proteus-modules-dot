# Proteus: кандидат Portable на четырёх свежих исходниках

Снимок Dot `360479fb6a6d87b5af94aff010d2c258fd39b4cd` задаёт контекст; патчи Dot в данном кандидате не накладывались. Проверка только по исходникам и инертному плану, не по собранным бинарникам.

| Компонент | Кандидат | Штатная поставка из указанного Desktop |
|---|---|---|
| Desktop | `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` | `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` |
| Core | `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` | `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` |
| Modules | `34051698018278e1601defaf248d81fecbdf92c1` | `6b19a3db78afaacb778c90e023cb818f0a28f121` |
| Extensions | `9b9334bd89178befdd56abb57e3757fe5f511477` | `3b1141183d29c7ba24ef91b8a4daff7e73023c25` |

## Что не изменилось на границе сборки

- **Rust-контракты.** Git-дерево Core `crates/proteus-contracts` совпало с прежним пином Desktop: `a28ed5b831cad3d23de8d90221c0c8e9616cb643`, отличий в файлах и режимах нет. Это не тождественность всего Core: `proteus-module-protocol` поменял `src/v3/runtime.rs` и `runtime_tests.rs`. Desktop по-прежнему линкует `proteus-contracts` на `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`, а Modules шесть Core-крейтов на `8b2ad89bfd2881168b308859c10cdf2757deb3cf`: смена checkout не меняет Git-зависимости.
- **Hook SDK.** На старом и новом Core одно дерево `examples/modules/hook-process`: `fdaf6c57d66248025821097813e7c6dd62028d3d` (16 файлов). Modules в обеих версиях использует тот же `sdk-pin.json` (`80f9feace4d6d533a71fdd383dd2190d7e175c65`). Все 5 SHA-256 JavaScript из pin совпали с реальными байтами в новом Core; со старым те же blob. Указанный внутри pin upstream `d6939cad…` не равен checkout Core, и упаковщик сопоставляет именно содержимое этих пяти файлов.
- **Расширения.** Все 13 манифестов `packages/*/extension.json`, которые берёт штатный `package.py --bundle`, остались побайтно прежними. Реальные `desktop_compatibility` и `verify_extension_source` приняли 13/13: протокол 4, 34 уникальные обязательные возможности поддержаны из 48 возможностей Desktop. Выборку не увеличивали экспериментами/отложенными каталогами. Бинарники и обмен с расширениями не проверялись.
- **Зависимости.** Четыре корневых `Cargo.toml` и `Cargo.lock` не изменились в сравнении старого/нового снимка. Lock blob: Desktop `66fe01343566cb1afcb7741f9208a36ebe223fb9`, Core `f838a4ce2a2b5044ec95d17f51b105d93b604f19`, Modules `f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2`, Extensions `73747c1308d3bdbe0171617922c07f2b5733299c`. Это не утверждение, что все манифесты внутренних пакетов одинаковы.

## Воспроизводимый план

В изолированном стенде 33 входных Git blob сверены по байтам (21 исходник/манифест и 12 скриптов Desktop). Реальный `sources.resolve` взял три явно заданных каталога вместо существующих соседних. Реальный `portable.main(["--full", "--plan"])` выдал «build» для всех четырёх, **не разрешал источники сам**, не создавал `build/`, не запускал внешних процессов. Для проверки реальных путей нужен отдельный preflight, а не один `--plan`.

Ниже команды для уже имеющихся **одноразовых** чистых checkout; они не скачивают исходники и не меняют пины. `LAB` задаётся абсолютным путём к рабочей папке кандидата, не к рабочим каталогам пользователя.

```bash
set -euo pipefail
: "${LAB:?укажите абсолютный путь к четырём временным checkout}"
D="$LAB/Desktop"
H="$LAB/Core"; M="$LAB/Modules"; E="$LAB/Extensions"
check() {
    test "$(git -C "$1" rev-parse --verify HEAD)" = "$2"
    test -z "$(git -C "$1" status --porcelain --untracked-files=normal)"
}
check "$D" f4c129e9fefeb143a3ff568445f532fd6d0ec19b
check "$H" 0cfcafd8bf2ea2931446f29bcad49d16da1eb39b
check "$M" 34051698018278e1601defaf248d81fecbdf92c1
check "$E" 9b9334bd89178befdd56abb57e3757fe5f511477
unset PROTEUS_FORGE_BINARY PROTEUS_FORGE_VERSION
export PROTEUS_HARNESS_SOURCE="$H" PROTEUS_MODULES_SOURCE="$M"
export PROTEUS_EXTENSIONS_SOURCE="$E"
(cd "$D" && python3 scripts/portable.py --full --plan)
```

Для **отдельного будущего прогона** после этого: только на стенде без внешней сети и с уже проверенным Rust/Zig (Desktop по умолчанию использует Ghostty, Zig 0.17.0 и его кеш; `CARGO_NET_OFFLINE` сам не блокирует загрузчик Zig). В той же оболочке `(cd "$D" && CARGO_NET_OFFLINE=true python3 scripts/portable.py --full)`: без `--pinned`, без `cargo update` или генерации lock. При пустом кеше или несоответствии версий остановиться. Сверить четыре lock SHA до/после и происхождение всех четырёх компонентов в **новом** `build/Proteus/share/release-sources.json`. Затем, если архив действительно получен, запустить `python3 "$D/scripts/smoke_portable.py" "$ARCHIVE" --extensions-source "$E" --report "$LAB/new-sources-smoke.json"` на точном архиве (без GUI, тестовая модель); сверить его SHA-256, отчёт, Build IDs и запись источников. Это кандидат, не штатный релиз: не запускать `release.py prepare`, не обходить `release.py check`, не заменять рабочую поставку. Ни сборка, ни smoke, ни установка не выполнялись.
