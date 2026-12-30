# TUI — очередная нативная проверка

База Proteus-tui (proteus): `54df77824138052a7e426c74bdc9114b2049848a`, отдельная cumulatively patched disposable копия; CARGO_BUILD_JOBS=1, locked offline release.

- #1181: UI Markdown 7/7, в том числе `span_only_projection_matches_source_hook_with_math_fallback`.
- #1184: UI Fuzzy 6/6, включая compact boundary scores/positions.
- #1185: `clear_gate_preserves_keymap_results_on_unrelated_and_bound_keys` 1/1, настоящий TUI.

14/14 выполненных tests. Повторный запрос фильтра #1181 к crate opencode-tui запустил 0 tests; он не учитывается в числе успешных (тест уже выполнен opencode-ui). Очередь завершилась кодом 0. Вместе с PR #2977 38/38 в двух отчётах, не полный продуктов тестовый набор. Новая последовательная очередь начата для #1191 публичного запроса с тестовым Transport и точным порогом 131071/131072 URI bytes, #1060 и #1193. Для #1193 ещё нужна интеграционная проверка порядка ready/prune при задержанном worker; показанные ранее rchar — warm-cache счётчик read, не физическое дисковое чтение.
