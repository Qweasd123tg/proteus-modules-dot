# W396 · History-scale: не удерживать в памяти весь замер для расчёта сводки

В серии из 12 000 синтетических замеров **PSS процесса-наблюдателя снизился с 33 317 до 24 503 КиБ** по медианам шести пар. Это экономия у Python-стенда, не у Core, Desktop или модулей. Число замеров не связано с количеством сообщений.

В `examples/performance/history-scale/measurement.py` метод `Metrics.sample()` уже пишет полный замер в `samples.jsonl`. Для сводки он дополнительно сохранял в `self.small` все поля `subject` и метку времени до конца прогона. Теперь остаются только пять показателей памяти, фаза, длительность и пригодность интервала, CPU и счётчики. Набор показателей памяти общий для сохранения и расчёта. Сырые данные, возврат `sample()`, границы фаз, проверки полноты и лимиты прежние. Точная медиана всё ещё требует хранения данных: объём растёт линейно, но с меньшим коэффициентом.

## База и проверки

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, Dot `89dba9bad3b855847fa4b1c2fcb64f8b888204a1`. SHA-256 патча: `8c671f8f7950f52d836f50dbf9d2d1d26913f5ad7227d43eafa5fe0f90f208d6`. Патч самостоятелен. Проверены чистая база, применение до и после 26 правок стенда Dot с #1772 по #1918, идентичность итоговых деревьев и откат до исходного.
- CPython 3.12.16 и 3.13.5, `python -B -m unittest discover -q`: в каждой версии до и после 57/57 тестов history-scale на чистом Core, 59/59 на стеке; 9/9 common на чистом Core до и после.
- 104/104 парных сравнения: 26 сценариев × 2 базы × 2 версии Python. Сравнивались возвращённые наблюдения, записи JSONL, повторные расчёты, файл сводки и исключения. Из них 60 пар отказов: превышение PSS, потерянные процессы, неполная память, таймаут и одновременное нарушение двух условий. Пригодные и пересекающие границу интервалы различаются по-прежнему.
- 16/16 синтетических HTTP-кейсов `resume-idle`: 50 и 110 сообщений × полный контекст или хвост 10 × два повтора × стек до и после. В каждом проверены первый запуск, перезапуск и сохранность канонических данных, затем `launch_peaks.py` и `idle_timeline.py`. Реальные локальные процессы W343: Core `c85ee4f3`, Modules `cee43456`, opt-level=0; свежая версия здесь именно у Python-стенда. Внешних моделей нет. Активный AgentControl из W392 остаётся на HOLD: этот патч не меняет запуск, авторизацию или события.

## Как измерялось

Детерминированный вход вместо обхода процессов, две строки за замер (backend и modules), штатный Recorder с записью JSONL на tmpfs. До и после использовался стек Dot по #1918. Данные получены после последней записи и сборки мусора, до расчёта сводки. Замеры памяти Python и PSS процесса контроллера выполнены раздельно.

| Замеров | Удерживается в Python до, Б | После, Б |
|---:|---:|---:|
| 50 | 71 730 | 38 500 |
| 2 400 | 3 466 940 | 1 867 552 |
| 12 000 | 17 342 048 | 9 344 640 |

В CPython 3.13.5 `tracemalloc` в обоих порядках AB и BA дал одно и то же уменьшение для 12 000 замеров: 7 997 408 Б, или 46,1%. Отдельно в 12 новых процессах без трассировки памяти, по три пары AB и BA, PSS до составлял 33 313–33 369 КиБ, после 24 489–24 557 КиБ. Медиана анонимной части PSS: 28 420 → 19 602 КиБ. Диапазоны CPU пересекаются, ускорение не заявлено.

<details><summary>Повторить основной синтетический контроль</summary>

В каталоге `examples/performance/history-scale` до и после патча передать код ниже на stdin `python3.13 -B - heap` для памяти Python и `python3.13 -B -` для Linux PSS. Для временных файлов выбрать tmpfs. Абсолютный PSS зависит от интерпретатора и окружения; сверять стоит разницу и хеши. Ожидаемые SHA-256 в обоих деревьях:

- `samples.jsonl`: `d9a27d3d2d9cda1623b3357861d42bfe557ac56c613dceaddb76570dc42fe9cc`
- `measurement.json`: `7587f321e4d2e42eb476a2f7eb402a67bf7d0e937db2ab4f649385b92c5c60fc`

```python
# Run in examples/performance/history-scale, as python3.13 -B - [heap].
import gc, hashlib, sys, tempfile, tracemalloc
from pathlib import Path
from types import SimpleNamespace
import measurement as m, proc_sampler

class Clock:
    now = 1_000_000_000
    def monotonic_ns(self): return self.now
    def time_ns(self): return 1_888_888_888_000_000_000 + self.now
    def monotonic(self): return self.now / 1e9

clock = Clock()
m.time = proc_sampler.time = clock

class Input:
    root_group, clock_ticks, last, n = 'controller', 100, {}, 0
    def totals(self): return dict(samples=self.n)
    def sample(self, phase):
        i, old = self.n, clock.now
        self.n += 1
        clock.now += 50_000_000
        rows = []
        for j, group in enumerate(('backend','modules')):
            v = 1000 + (i * 43 + j * 53) % 3479
            ctr = {k: v*r for r,k in enumerate(('cpu_ticks','read_bytes','write_bytes','rchar','wchar'),1)}
            row = dict(group=group, pid=j+100, start_ticks=321+j, Rss=v*2, Pss=v, SwapPss=v//29,
                       Private_Clean=v//2, Private_Dirty=v//3, Pss_Anon=v//3, Pss_File=v//2,
                       Pss_Shmem=v//6, Shared_Clean=v//4, argv=['synthetic-path'],
                       interval_cpu_percent_one_core=.03*v if i else None, interval_counters=ctr if i else None)
            if not i%11: row.pop('Pss_File')
            rows.append(row)
        return dict(type='sample', sequence=i, phase=phase, processes=rows, root_pid=88, root_start_ticks=42,
                    memory_unobserved_owned=[], monotonic_ns=clock.now, wall_time_ns=clock.time_ns(),
                    interval_seconds=(clock.now-old)/1e9 if i else None, interval_start_monotonic_ns=old if i else None,
                    scan_duration_seconds=.0001)

with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    met = m.Metrics(Input(), p, SimpleNamespace(max_pss_mib=8000, timeout=600))
    met.mark('first_launch')
    gc.collect()
    if 'heap' in sys.argv: tracemalloc.start()
    for i in range(12000):
        if i and not i%257:
            met.mark(('first_launch','first_resident_idle','restart_launch')[i//257%3])
        if i and not i%13:
            met.mark(met.log.phase)
            clock.now -= 25_000_000
        met.sample()
        if i and not i%13: clock.now += 25_000_000
    gc.collect()
    if tracemalloc.is_tracing():
        print(tracemalloc.get_traced_memory())
        tracemalloc.stop()
    else:
        print([s for s in Path('/proc/self/smaps_rollup').read_text().splitlines()
               if s.startswith(('Pss:', 'Pss_Anon:', 'Rss:'))])
    met.close()
    s = met.summary()
    assert s == met.summary()
    m.save_partial(p, met)
    for name in ('samples.jsonl','measurement.json'):
        with (p/name).open('rb') as f: print(name, hashlib.file_digest(f,'sha256').hexdigest())
```

</details>
