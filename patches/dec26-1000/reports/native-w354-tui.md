# TUI — нативная проверка после корректировки #1164

База Proteus-tui, ветка proteus: `54df77824138052a7e426c74bdc9114b2049848a`. Проверка на отдельном накопительном рабочем дереве с патчами до #1179; не main продукта. После устранения пяти E0061 в существующем тесте (`Shown::of`/`refresh`, прежний сценарий видимого вложения) выполнялись Rust release-тесты последовательно, `CARGO_BUILD_JOBS=1`.

| Патч | Тест | Итог |
|---|---|---|
| #1160 | `media_inputs_gate_allows_metadata_changes_but_rejects_new_bytes_or_mime` | 1/1 |
| #1160 | `permission_source_projects_only_the_original_input_and_metadata` | 1/1 |
| #1164 (исправлен PR #2973) | `hidden_attachments_skip_hashes_but_enabling_checks_current_bytes` | 1/1 |
| #1167 | `bounded_error_matches_the_full_native_ansi_projection` | 1/1 |
| #1174 | `deferred_prose_location_keeps_the_hit_token_and_exact_wrapping` | 1/1 |

Пять из пяти; последовательный процесс завершился кодом 0. В предыдущем последовательном запуске, до ошибки компиляции теста #1164, успешно прошли #1177 SSE (5/5), #1179 Markdown (6/6) и #1171 Select (8/8). Всего 24/24 выполненных нативных узких теста. Это не полный тестовый набор или замеры всего приложения. Нулевой вклад в счётчик патчей, только дополнительное подтверждение.
