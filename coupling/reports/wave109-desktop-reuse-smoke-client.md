# Desktop: один HTTP-клиент на Portable smoke

База `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`. Патч `reuse-smoke-client.patch`, SHA-256 `ffde4cf51ed4b0b614923ddde2793c103c48df607aa0895c6b8fa03a93f69f18`.

Семь запросов локальной проверки теперь используют один клиент urllib с прежним явным отключением прокси. Каждый вызов по-прежнему создаёт свой Request; токен добавляется только на нужных запросах. Методы, адреса, таймаут, обработка ошибок, проверки доступа, истории и журнала не менялись.

`python3 -B witness.py` сравнил `clean/scripts/` и `tree/scripts/` на подставном транспорте: **7 → 1** создание клиента, те же **7** запросов. Методы, URL, тело, заголовки и результаты, включая 401, совпали. Это не замер времени или сетевых соединений.

Проверки из корня Desktop:

```sh
python3 -B -m unittest discover -s scripts -p test_release.py -k Smoke -v
python3 -B -m unittest discover -s scripts -p test_release_smoke_report.py -v
```

**5/5 до, 6/6 после**, строгое применение и откат прошли. Полный smoke, сервер, реальная поставка и CI не запускались.

[A/B транспорт](../diagnostics/wave109-portable-smoke-client/witness.py).
