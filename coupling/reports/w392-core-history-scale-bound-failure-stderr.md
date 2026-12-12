# W392 · Core / history-scale: ограничить память при чтении лога неудачного прогона

База Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`; Dot до выпуска `23a76b23b552d9e931a61a13d277ba9c95c22861`. SHA-256 патча `0ecd197cf7301ad1ce0ab192dda6b424355b46716e4659f9a2a07d0d2430b928`. Изменены только Python-файлы в `examples/performance/history-scale`.

Раньше при ненулевом коде возврата проверяющего процесса или драйвера весь stderr загружался в память для вывода последних 3 000 или 6 000 символов соответственно. Теперь оба обработчика читают файл одинаково: блоками по 32 768 символов, с сохранением нужного хвоста. Содержимое на диске не обрезается. Чтение по-прежнему линейное по размеру файла: это сохраняет проверку кодировки в том числе в начале лога, нормализацию переводов строк и границы символов. Это память Python-стенда при ошибке, не выигрыш приложения или штатного запуска.

## Проверка

- Чистый Core: по 58/58 проверок на Python 3.12.16 и 3.13.5. С предыдущими патчами стенда: по 59/59. Команда из указанного каталога: `python3 -B -m unittest discover -q`.
- 22 предыдущих патча Dot: 1772, 1778, 1783, 1788, 1794, 1798, 1804, 1810, 1817, 1822, 1828, 1834, 1840, 1845, 1850, 1856, 1862, 1868, 1879, 1884, 1889, 1896. Патч применяется с `--whitespace=error-all` до и после них, полученные исходники одинаковы. Обратное применение восстанавливает предыдущее состояние.
- На каждой версии Python отдельно: 204 сопоставления с исходным срезом, в том числе пустые файлы, границы декодера и блока, CR/LF, кириллица, emoji, U+2028 и U+2029; 4 отказа на некорректном UTF-8. Два реальных вызова run_verifier с синтетическим дочерним процессом, коды выхода 0 и 9: полный лог сохранён побайтно, сообщение ошибки совпало. Проверен общий механизм обоих хвостов, не полный активный сценарий.
- Синтетика, один замер каждого способа, файл 8 388 616 байт. Пик tracemalloc, в байтах: Python 3.13.5 **41 948 731 → 139 973 / 142 973**, Python 3.12.16 **41 948 787 → 140 029 / 143 029** для 3 000 / 6 000 символов. Размер пика зависит от состава символов и платформы.

Повтор измерения из каталога стенда:

```python
from pathlib import Path
import tempfile, os, sys, gc, tracemalloc
from types import SimpleNamespace
from active import stderr_tail
from run import run_verifier
def measure(f):
    gc.collect()
    tracemalloc.start()
    try:
        v=f()
        return v,tracemalloc.get_traced_memory()[1]
    finally: tracemalloc.stop()
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    p=root/"test.log"
    count=0
    for length in (0,1,2999,3000,3001,5999,6000,6001,8191,8192,8193,32767,32768,32769,65535,65536,65537):
        for sample in ("a","ж😀y\r\nβ\r","\r\n","\r", "😀", "x\u2028q\u2029"):
            p.write_text((sample*(length//len(sample)+1))[:length])
            for limit in (3000,6000):
                assert stderr_tail(p,limit)==p.read_text()[-limit:]
                count+=1
    print('parity',count)
    for offset in (0,8191,32768,65537):
        p.write_bytes(b'B'*offset+b'\xff'+b'y'*65537)
        try: stderr_tail(p,6000)
        except UnicodeDecodeError:pass
        else:raise AssertionError("invalid input accepted")
    print('malformed',4)
    with p.open('wb') as out:
        for _ in range(128): out.write(b'x'*65536)
        out.write('☃\r\nend'.encode())
    for limit in (3000,6000):
        old,a=measure(lambda:p.read_text()[-limit:])
        new,b=measure(lambda:stderr_tail(p,limit))
        assert old==new
        print('peak', limit,a,b,p.stat().st_size)
    (root/'workspace').mkdir()
    args=SimpleNamespace(env=dict(os.environ), fixtures=root, timeout=10)
    for returncode in (0,9):
        command=[sys.executable,'-c',f"""import sys;sys.stderr.buffer.write(('abc💡\\r\\n'*33000).encode());sys.exit({returncode})"""]
        try:run_verifier(args,root,command,"probe")
        except RuntimeError as exc:
            assert returncode==9 and str(exc)=="probe failed: "+(root/"probe.stderr.log").read_text()[-3000:]
        else:assert returncode==0
        assert (root/"probe.stderr.log").read_bytes()==('abc💡\r\n'*33000).encode()
    print('subprocesses',2)
```

## Отдельно: почему не опубликован прототип передачи родителя

Устранить только несовпадение аргументов launcher недостаточно. В экспериментальной копии синтетическому родителю заранее выдавался UUID, а генератор сохранял его в исходной сессии. После проверки идентификаторов и пути рабочей области запуск доходил до возобновления. В двух контрольных опытах с одним участником и 16 сообщениями (обычная история и сжатие до 4) управление ходом завершилось TimedOut. Эти опыты проведены на ранее собранных Core `1f2dd17e` и Modules `f01caab3` с экспериментальным стендом; не выдаём их за нативный прогон свежей версии.

Проверка исходников текущего Core обнаружила отдельное несовпадение контрактов. В `crates/proteus-core/src/app_server/stdio.rs:51–55` родитель допустим только при свежем старте. В `app_server/stdio/session.rs:27–31` возобновление непустой сессии намеренно не повторяет SessionStarted. Однако `core/agent_control/process/child.rs:183–192,306–323` ожидает именно это событие, а `core/agent_control/process/run_turn.rs:41–59` ждёт идентификации до отправки первого хода. Таймаут согласуется с этим, но без отдельной трассировки точка ожидания в нативном прогоне не доказана.

Для честного замера нужен явно поддерживаемый сценарий: например, первый старт настоящего дочернего процесса и накопление истории до измеряемого интервала. Такой сценарий измерит повторное использование процесса, а не холодное восстановление, поэтому его следует маркировать отдельно. Прототип не включён в патч. CLI, изоляция, журнал, идентификация и проверки владельца не меняются. Успешного активного прогона здесь нет.
