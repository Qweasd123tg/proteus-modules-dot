# P9 / PR22: штатная проверка исходников поставки

Штатный `python3 -B scripts/release.py check --tag v0.1.0-alpha.3` прошёл на чистых рабочих деревьях. Это только проверка совпадения закреплённых ревизий, файлов-маркеров и версий; тег не создавали и не публиковали. Исходники взяты из четырёх репозиториев:

| Компонент | Commit | Git tree |
| --- | --- | --- |
| Desktop | `f6edc7231940092f83b4f99b05ed24acb20cf3d2` | `7c8ee24f1a21ff5a44827de44ab39eeb0e6c4e02` |
| Core | `52222101f566875c8ca102a522130fa172d3bede` | `97cc105759eed6c2235715f289f2da6d0ef5aa38` |
| Modules | `83d532b72a8c0fbfa5af44930242f2a7ec94e7ec` | `21f710ac889a3a7726a09c52c209ded4afc563bf` |
| Extensions | `f810494c64b658333c33f3bcc50181e1c7ec3a16` | `d309cf22aa1e66407521086ff59e838b82d6bf88` |

Из Desktop, указав явные каталоги этих трёх зависимостей:
```sh
PROTEUS_HARNESS_SOURCE="$CORE" PROTEUS_MODULES_SOURCE="$MODULES" \
  PROTEUS_EXTENSIONS_SOURCE="$EXTENSIONS" python3 -B scripts/release.py check --tag v0.1.0-alpha.3
python3 -B scripts/portable.py --plan --full
```

Второй вызов перечислил все четыре компонента к сборке и не создал каталог `build`. Для этой ревизии Desktop проверен локальный Rust/Cargo 1.100.1 на компиляции минимальной программы. `cargo metadata --locked --no-deps` прочитал 6 пакетов и штатный бинарник `proteus-native` с `ghostty-vt` по умолчанию. Это не проверка линковки.

На текущем стенде `pkg-config` не видит dev-библиотеки XCB, xkbcommon, fontconfig, FreeType, Wayland, Vulkan и EGL; в PATH нет clang, lld и Zig. В штатной сборке с `ghostty-vt` нужен Zig 0.17.0. Сборку Desktop или Portable не запускали. Готовый архив можно проверять штатным smoke без открытия окна; пакет и его запуск не проверялись, PR22 не закрыт.
