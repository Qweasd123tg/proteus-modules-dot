# Desktop: не читать Cargo.toml для пустого выбора features

База `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`. Патч `skip-unneeded-ghostty-manifest.patch`, SHA-256 `5c3f947de92086dad94bd60363384e5f0791626cefd9cdda24b5dbe89a28a7fd`.

Если команда явно отключила стандартные features и не запрашивает ни одного отдельного feature или `--all-features`, выбору Zig не нужен манифест. Этот путь больше не открывает и не разбирает `Cargo.toml`. Для остальных путей сохранены порядок обхода, aliases и разделитель Cargo/libtest `--`. Проверка манифеста самим Cargo и лицензионная проверка не менялись.

`python3 -B witness.py`: **5 324 совпавших решения** на фиксированном Desktop-манифесте и трёх синтетических; **5 324 → 5 156** чтений манифеста в этой матрице. Это счётчик операций, не замер скорости сборки.

```sh
python3 -B -m unittest discover -s scripts -p test_release_desktop_toolchain.py -v
python3 -B -m unittest discover -s scripts -p test_release_runner_selection.py -v
```

**32/32 до, 33/33 после**. Новый контроль красный на базе для двух форм, строгие применение и откат прошли. Cargo, Zig, реальный релиз и CI не запускали.

[Сценарий сравнения](../diagnostics/wave116-ghostty-selection/witness.py); для повтора сохраните точный `Cargo.toml` Desktop как `Desktop-Cargo.toml`.
