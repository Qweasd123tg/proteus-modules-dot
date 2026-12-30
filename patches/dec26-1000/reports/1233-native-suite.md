# #1233: накопленная нативная проверка Markdown Render

Базовый Extensions SHA `ba68e6742784d662b0d72aa8d53bf869276d03e1`, проверенная cumulative source chain через #1230/#1231/#1233. inlines.rs `450c6f4d12062f667e1ff57f2422bca10c67d490`, exact pinned Rust release test build.

Полный набор тестов пакета Markdown Render: **281 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out**, 126.49 s на стенде. Включает GFM oracle по CRLF, LF wide, nested named links и ранее существующие Markdown/HTML/диагностические тесты. Число не является сравнительным замером времени продукта или полного Desktop; сквозной native app/plugin/реальный GPU не проверялись. Команда: release test binary, `--test-threads=1`.
