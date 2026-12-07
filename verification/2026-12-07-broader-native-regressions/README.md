# Расширенная нативная проверка P5–P8

На Linux с Rust 1.95 и штатными синтетическими reference/storage-компонентами:

- [9/9 hook_runtime](hook-runtime.txt): отмена, таймаут, JS/TS хуки, остановка и сохранение результата. Дерево Core `fb3349dd538860ecb98737772ec81cb391f794a1`, ELF `43b4895969b831a3e855c8c6957fd4c9a3c668c6253331d45d991d028e2ddc72`.
- [25/25 process_agent_pool](process-pool.txt): допуск, удержание и повторное открытие, остановка, сохранение состояния тестовых процессов. Дерево `f3bbf6908fcd2beeb59aa2b0cfddf1d5aecbfc98`; Core CLI `4b7df9101246a3fae8a8d837a7a8c81bac907186f780da826c2cd1912c358bf9`.
- [80/80 HTTP Core libtest](http-application.txt) из группы `app_server::http::tests::` с фильтром `--skip workspace_git`. Дерево `f3bbf6908fcd2beeb59aa2b0cfddf1d5aecbfc98`, ELF `303579b79e251bc97a8b559ea94cca6efa037a3d1cd2af33e4e8eedfab3efd6c`. Разница между этими деревьями — тесты ACP и возобновления; производственный Core одинаков.

Не весь Core, не тесты Git-маршрутов, не сборка Desktop или выпуск. PR-14 на базе E77 проверяется отдельно. Никакие изменения не влиты в основные репозитории.
