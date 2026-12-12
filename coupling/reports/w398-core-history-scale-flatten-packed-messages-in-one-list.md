# W398 · Один список для распаковки блоков истории на стенде

В `examples/performance/history-scale/journal.py` функция `unpack_messages` проверяет цепочку блоков с конца истории. Раньше она сохраняла все блоки по 16 сообщений и затем ещё раз собирала ссылки на те же сообщения в плоский список. Теперь записывает ссылки сразу в один список от новых сообщений к старым. После проверки всей цепочки разворачивает его на месте и только тогда заменяет дескриптор. Текст и объекты сообщений раньше тоже не копировались, экономия касается самих списков. Предварительного выделения памяти по непроверенному числу сообщений нет.

**Результат небольшой и относится только к Python-стенду.** При распаковке 50 001 строки с неполным крайним блоком пик снизился на 595 309 Б. Во всей проверке `seed_summary` для истории 50 000 строк с хвостом 40 000 разница составила только 17 456 Б: максимум приходится не на сборку списка. PSS Proteus, запуск чата и расход клиента этот патч не меняет. Код Rust, формат хранилища, параметры запуска и права не затронуты. Запуск дочерней сессии AgentControl остаётся отдельным открытым вопросом. Его события не имитировались.

## База и проверки

Core `eaf1a4a433fb773f6031e7a17749eb695aaf453f`. Dot `1840e0ab364bf3087a5283c0a5495c43ef6c43f5`. SHA-256 патча `cee53877ad8230681bf93c4366ca87a1185ac14fda2c501587b6fcd026e8c561`. Применяется самостоятельно: проверены `git apply --check --whitespace=error-all`, одинаковые итоговые деревья при применении до и после #1924 и #1930, обратное применение на обеих базах.

- В каталоге `examples/performance/history-scale` команда `python -B -m unittest discover -q` прошла 59/59 на CPython 3.12.16 и 3.13.5 до и после, с двумя патчами Dot и без них. Всего восемь прогонов.
- 2 520 сравнений до/после: 15 размеров от 16 до 513, 21 вариант цепочки, два расположения массива (история и запрос модели), две версии Python, две базы. Для 240 успешных проверок совпали байты результата, включая исходный порядок и Unicode. Для 2 280 отказов совпали класс, сообщение исключения и неизменённый вход. Включены укороченные и лишние блоки, ошибка в глубине цепочки, несовпадение хеша или размера, отсутствие файла, неверные ссылки, JSON и UTF-8.
- Две синтетические истории созданы локально через `session_index_fixture` и JSONL-модуль W343 (Core `c85ee4f3`, Modules `cee43456`, не новая сборка приложения). Для 5 001 / 33 все восемь запусков `verify.py seed` дали побайтно одинаковый результат. Для ошибочно указанного хвоста 34 все восемь сохранили прежнее содержимое файла и вернули `ValueError: expected exactly the declared synthetic tail compaction`. Для 50 000 / 40 000 совпали все четыре JSON-сводки по 3 981 073 Б (сериализация с отступом 2 без завершающего перевода строки); набор файлов и SHA-256 всех 5 626 исходных файлов сверены после каждого запуска. Внешние модели и пользовательские журналы не использовались.

## Что измерялось

CPython 3.13.5, дополнительные аллокации по `tracemalloc` в байтах. Первые три строки измеряют только `unpack_messages`. В каждой строке четыре пары в порядке AB/BA; каждый вариант выполнялся в отдельной копии одного подготовленного интерпретатора (`fork`), чтобы предыдущая распаковка не влияла на следующую. Пики совпали в четырёх повторах каждого варианта. Последняя строка измеряет `seed_summary` целиком на истории из генератора W343, медианы двух запусков на вариант в порядке ABBA.

| Проверка | Пик до | Пик после |
|---|---:|---:|
| 16 сообщений | 42 248 | 42 248 |
| 5 000 сообщений | 6 579 974 | 6 536 113 |
| 50 001 сообщение | 66 949 042 | 66 353 733 |
| Вся проверка 50 000 / 40 000 | 75 368 948 | 75 351 492 |

В дополнительном прогоне на 50 000 строк в одном общем интерпретаторе медиана распаковки изменилась с 65 984 854 до 65 389 345 Б, но в одной из четырёх пар пик после правки был выше. Число байт не стоит переносить на другие интерпретаторы и среды.

Контроль процессорного времени без `tracemalloc` (по десять пар AB/BA после прогрева, `time.process_time_ns`): 5 000 строк 92,16 → 89,58 мс, меньше в 6/10 пар; 50 001 строка 591,30 → 551,35 мс, меньше в 7/10 пар. Разброс на длинной истории 499–817 и 500–845 мс. Стабильного ускорения не заявляю.

<details>
<summary>Как повторить изолированный замер на Linux</summary>

Сохранить как `probe.py`. В пустом временном каталоге выполнить `python3.13 -B probe.py BEFORE AFTER 50001`, передав абсолютные пути к двум каталогам `examples/performance/history-scale` из полных деревьев Core. Для другого размера заменить последнее число. Скрипт создаёт подкаталог с синтетическими блоками, проверяет SHA-256 всей распакованной последовательности вне замера. Последняя пара чисел в строке: текущая память и пик в байтах.

```python
import gc, hashlib, importlib.util, json, statistics, sys, time, tracemalloc
from pathlib import Path
def load(path):
    spec=importlib.util.spec_from_file_location("j", Path(path)/"journal.py")
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m);return m
def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode()
old,new=map(load,sys.argv[1:3])
n=int(sys.argv[3])
session=Path("pack"+str(n)).resolve()
shared=session/"blobs/shared"
shared.mkdir(parents=True)
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from test_harness import message
msgs=[message(i) for i in range(n)]
key=None
for start in range(0,n,16):
    raw=encode(dict(previous=key,messages=msgs[start:start+16]))
    key=hashlib.sha256(raw).hexdigest()
    (shared/(key+".bin")).write_bytes(raw)
size=len(encode(msgs))
ref=hashlib.sha256(encode(msgs)).digest()
desc=dict(head=key,count=n,json_bytes=size)
del msgs
def run(mod):
    body=dict(mutation="append",compaction=None,messages=desc)
    expanded=len(encode(body))-len(encode(desc))+size
    gc.collect()
    tracemalloc.start()
    mod.unpack_messages(session,"history_mutated",body,expanded)
    current,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert len(body["messages"])==n and hashlib.sha256(encode(body["messages"])).digest()==ref
    return current,peak
import os, sys
for i in range(4):
    for mod in ((old,new) if i%2==0 else (new,old)):
        pid=os.fork()
        if not pid:
            print(n, i,"old" if mod is old else "new",run(mod),flush=True)
            os._exit(0)
        code=os.waitpid(pid,0)[1]
        assert not code,code
```
</details>
