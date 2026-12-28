# Где проходит время до готовности истории

Диагностический прогон на той же паре бинарников, что B в [сравнении Core #0833](0833-core-headless.md). Core tree `386b3001913fa579bd6769cbf93ce3fe53cc8956`, Modules tree `8e9d53ea48a46659ae48f6f8b0dd9b15d089b376`. Нативный Linux CPU3, без GUI и модели, синтетика, системный кэш ОС не сбрасывался. Замерено два холодных открытия на 5 000 и три на 50 000, плюс контроль повторного открытия и журнала.

| Участок до готовности | 5000: время / CPU воркера, мс | 50 000: время / CPU воркера, мс |
|---|---:|---:|
| `open_display_snapshot` | 65 / 55 | 371 / 320 |
| `open_snapshot` | — | 251 / 230 |
| Чтение записей | 41 / 25 (одна display-страница) | 563 / 440 (семь канонических страниц) |
| Объединение всех интервалов запросов к хранилищу | 135 | 1202 |
| От старта Core до ready | 367 | 2145 |

При 50 000 первый запрос отдаёт только 88 байт и виден переход на каноническое чтение. Семь ответов несут **25 690 755 байт**. При 5000 используется display-ветка. Это хорошая точка для проверки, почему хранилище делает дорогую попытку проекции, а затем открывает каноническую выдачу, и можно ли сохранить текущие правила без повторной работы. CPU-выборка Core на той же паре указывает также на повторное построение промежуточных структур при JSON-разборе. Количество вложенных стеков не суммируется и не означает долю от времени запуска.

Монитор проксирует точные байты в stdio и отмечает границу запроса и последнего байта ответа общими монотонными часами Linux. CPU из счётчиков процесса с дискретностью одного тика. Интервалы включают ожидание, выполнение и проксирование, измерены с накладными расходами наблюдателя. Они не доказывают, что весь остаток — одна фаза Core, и не являются замером ускорения. Условия выбора display-пути, проверки и поведение не менялись.

```text
rows 5000 status complete trials 2
cold-ms 375.8 prefix-calls {'initialize': 1, 'open': 1, 'read_cache': 8, 'open_display_snapshot': 1, 'read_display_records': 1, 'describe': 1, 'release_snapshot': 1, 'write_cache': 5, 'read_metadata': 3}
cold-ms 358.0 prefix-calls {'initialize': 1, 'open': 1, 'read_cache': 6, 'open_display_snapshot': 1, 'read_display_records': 1, 'describe': 1, 'release_snapshot': 1, 'write_cache': 3, 'read_metadata': 3}
initialize runs 2 median wall/cpu ms, reply B 0.49 0.0 826.5
open runs 2 median wall/cpu ms, reply B 0.56 0.0 1203.0
read_cache runs 2 median wall/cpu ms, reply B 3.99 5.0 550.0
open_display_snapshot runs 2 median wall/cpu ms, reply B 64.62 55.0 524220.0
read_display_records runs 2 median wall/cpu ms, reply B 40.81 25.0 1835427.0
describe runs 2 median wall/cpu ms, reply B 0.75 0.0 1203.0
release_snapshot runs 2 median wall/cpu ms, reply B 0.63 0.0 58.0
write_cache runs 2 median wall/cpu ms, reply B 22.61 0.0 567.0
read_metadata runs 2 median wall/cpu ms, reply B 1.12 0.0 237.0
cold/covered ms 366.91 134.97
rows 50000 status complete trials 3
cold-ms 2164.2 prefix-calls {'initialize': 1, 'open': 1, 'read_cache': 3, 'open_display_snapshot': 1, 'open_snapshot': 1, 'read_records': 7, 'describe': 1, 'release_snapshot': 1, 'write_cache': 1, 'read_metadata': 3}
cold-ms 2145.0 prefix-calls {'initialize': 1, 'open': 1, 'read_cache': 4, 'open_display_snapshot': 1, 'open_snapshot': 1, 'read_records': 7, 'describe': 1, 'release_snapshot': 1, 'write_cache': 1, 'read_metadata': 3}
cold-ms 2074.1 prefix-calls {'initialize': 1, 'open': 1, 'read_cache': 3, 'open_display_snapshot': 1, 'open_snapshot': 1, 'read_records': 7, 'describe': 1, 'release_snapshot': 1, 'write_cache': 1, 'read_metadata': 3}
initialize runs 3 median wall/cpu ms, reply B 0.49 0.0 827
open runs 3 median wall/cpu ms, reply B 0.51 0.0 1203
read_cache runs 3 median wall/cpu ms, reply B 1.81 0.0 236
open_display_snapshot runs 3 median wall/cpu ms, reply B 371.0 320.0 88
open_snapshot runs 3 median wall/cpu ms, reply B 251.17 230.0 679
read_records runs 3 median wall/cpu ms, reply B 562.51 440.0 25690755
describe runs 3 median wall/cpu ms, reply B 0.89 0.0 1204
release_snapshot runs 3 median wall/cpu ms, reply B 0.52 0.0 59
write_cache runs 3 median wall/cpu ms, reply B 1.77 0.0 142
read_metadata runs 3 median wall/cpu ms, reply B 1.23 0.0 237
cold/covered ms 2145.04 1201.89
```
