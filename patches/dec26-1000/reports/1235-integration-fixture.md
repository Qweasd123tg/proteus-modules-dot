# #1235: необязательная интеграционная проверка для стенда

Дополнение к `a_plugin_image_preview_is_bounded_and_keyed` (не новый production patch). Exact apply/reverse на TUI базе `54df77824138052a7e426c74bdc9114b2049848a`: diffs.rs pre `78e664e7db13f1886180b352139b84f932513640` → `7c10e3c3c169ff6ede76f63c36a08b8877c5a21c`. SHA256 dd4e4b658a80faf718e66605743dfac88673710faafc03e2eaf6c63c73c77926.

Устанавливает локальный тестовый byte cap 48KiB (продукт не затрагивает), генерирует корректный PNG header dimensions 8×4 при decoded length 64KiB+3; host должен отказать. Сохраняет прежний huge-dimension refusal и обычное PNG открытие/закрытие. Запускать на актуальной накопленной TUI сборке тест `a_plugin_image_preview_is_bounded_and_keyed` с `CARGO_BUILD_JOBS=1`. Сам integration fixture ещё не запускался, не является подтверждением UI. Production helper parity и замер находятся в #1235.
