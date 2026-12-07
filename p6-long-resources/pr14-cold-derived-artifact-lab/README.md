# P6: отдельная задача с сохранённым артефактом

Лабораторный патч к исторической основе P2, **не к текущему Core main**. Применять поверх дерева `9989b11fda8fa8e14eb35fa0f5c88756af50f479` из серии лаборатории [P2](https://github.com/Qweasd123tg/proteus-modules-dot/tree/0149febb52fbbc724fadb39588949704b8058d78/architecture/p2). После `git apply --index 0001-result-owned-artifact-lab.patch` проверьте `git write-tree`: `7e43e69b36768e2450fb5ea938a1706951deb963`. Обратное применение восстановило исходное дерево.

С флагом `--result-artifact` отдельная задача без сессии сохраняет 92 байта, выводимые из принятого типизированного результата. Запись файла предшествует записи результата. Наличие файла без принятого результата не разрешает чтение. Второй процесс без установленных вычислительных компонентов прочитал ровно сохранённые байты, не перезапуская расчёт. JSONL и SQLite прошли: подменённый и отсутствующий файлы, а также корректный файл под другой записью без принятого результата отклонены. Прежний режим не открывает отдельное пространство этого опыта.

Для прогона соберите `proteus-local-aggregate` с `cargo build --locked --no-default-features -p proteus-core --bin proteus-local-aggregate --features local-aggregate-lab-pinned-fixtures`. Перед сборкой укажите SHA двух установленных проверочных вычислительных программ через `PROTEUS_LAB_AGGREGATE_FOLD_SHA256` и `PROTEUS_LAB_AGGREGATE_SORTED_SHA256`. В одном каталоге установки должны быть бинарник лаборатории и эти две программы с именами `proteus-lab-aggregate-fold` и `proteus-lab-aggregate-sorted`; в другом только тот же бинарник лаборатории. Запустите:

```sh
python3 scripts/verify-lab-result-artifact.py \
  --writer /path/to/writer/proteus-local-aggregate \
  --reader /path/to/reader/proteus-local-aggregate \
  --lab-sha256 "$LAB_SHA" \
  --store /path/to/matching/proteus-session-storage-module \
  --store-sha256 "$STORE_SHA" --scratch /path/to/empty/stand
```

[Деревья, SHA бинарников и результаты нативного прогона](verification.json). Это не хранилище произвольных файлов, не новый интерфейс продукта и не проверка на потерю питания. Полный P6 требует продуктового владельца и сохраняемой ссылки с размером и контрольной суммой произвольного артефакта, а также правил удержания и уборки.
