# 06h: независимый нативный stdio-прогон integer_span/v1

**Граница доказательства:** запущен только отдельный Rust fixture-worker, не Core. Неизменённый ELF длиной 2 129 552 байта из проверенного build receipt `5b90919eaf644322c2b45ccff54d2356cde264fe1c7b688ab6e0b89085352e90`, SHA‑256 ELF `2d22b594b8ee5738d608a7f341f488b6e1782f90a74edd61da8681ad7ccc6bda`, права 0555, SHA совпал до и после. Сборка гибридная: точные совместимые 06h Protocol/SDK и уже проверенные зависимости Contracts 06a; полного Core libtest или production-сборки 06h нет. Никакая модель, Workflow или инструмент не запускались.

В положительном процессе прошла обычная stdio инициализация component v3 / contract v1, четыре typed ответа (один элемент, дубликаты, крайние i32, 64), две обычные ошибки границы (0 и 65, код -32000), затем точный положительный результат **на том же процессе**. Учитывались все кадры: 0 host callbacks, 0 лишних кадров, 0 оставшихся файлов. Свежий отдельный процесс отказал несовместимой соседней версии v2: stdout пуст, код 1, stderr `Error: unknown process contract integer_span/v2`. В исходнике SDK проверка `validate_initialize` до factory; телеметрии входа в factory в данном ELF не было. Вывод о порядке — из исходников, не дополнительное нативное наблюдение.

## Стенд и воспроизведение

Взяты обычное framing, одноразовые каталоги, таймаут и проверка JSON-RPC ID из ранее пройденного `plan_wire.py` (SHA-256 `543c7c587ef71db508b7760bd1f1b909d95d59fcafeb4d6b3eedc901ed0cf0cf`). Для unary — `result={min,max,count}` без вложенного `result.result`. `config_schema` приходит как null; пустой `_meta` не сериализуется.

Изолированный сетевой namespace bubblewrap на этом стенде не стартовал даже с `/usr/bin/true`: `bwrap: loopback: Failed to create NETLINK_ROUTE socket: Operation not permitted`. Без эскалации и только после допуска пришлось явно выбрать проверенные правила libseccomp из baseline 05n: запрет `socket` / `socketpair` для всех семейств кроме AF_UNIX, чистый env и FD, изолированный временный профиль. Отдельный отрицательный контроль и повтор внутри драйвера подтвердили отказ AF_INET и AF_INET6 с EPERM, и нормальный AF_UNIX socketpair. Это **не filesystem sandbox**, не обещание запрета доступных AF_UNIX endpoints для произвольного ELF, не трассировка всех системных вызовов; проверялся известный герметичный fixture с чистым stdout-протоколом. В неизвестном окружении дефолт драйвера остаётся bwrap и не переходит на более слабый режим автоматически.

Для повторения той же проверки после отдельного допуска:

```sh
python3 -B span_stdio.py \
  --scratch "$ROOMY_TEST_DIR" \
  --worker "$VERIFIED_ABSOLUTE_ELF" --worker-sha256 "$RECEIPT_SHA256" \
  --isolation seccomp-af-unix --execute
```

Без `--execute` только файловая проверка. Нельзя принимать произвольный Cargo ELF, старый worker или подбирать SHA вместо исходной квитанции. Тестовая арифметика не заявляет готовности production admission, обычных чатов, прямого запуска через Core или всего PR‑06.
