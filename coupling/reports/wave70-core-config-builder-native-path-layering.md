# Config Builder: исходный Path, точная проверка применения

Dot `a7493e003c20c2cab705ddd251fc0f104c41292c`, кандидат `coupling/candidates/core-keep-native-path-in-config-builder-target-metadata.patch`. Raw Git blob `27b4b19197535302965e072ac6ad9e9a9d081b92`, 2645 Б, SHA-256 `11ef9740523236a6336c5b4a21cec72bcf8072813bcb0a61a281da41e55b2057`.

После повторного подключения к точному cloud computer не найдены прежние Core+30 `27701414428527ea5996d2b1f8a8b3d06cf954d6`, checkout, warm target/ELF, pinned rustc и прежние артефакты. В PATH нет cargo/rustc. Свободное место — в новом пустом workspace, не старый тёплый target. Поэтому **ноль запущенных штатных тестов**, никакой загрузки зависимостей или второй сборки.

**Что действительно проверено.** На точных двух файлах upstream Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` отдельный Git-индекс применил только builder-hunk #0286 (штатный preimage нового патча), полностью применил кандидат и реверсировал обе операции побайтно. Builder blob `bd57f978… → 133d1d62… → 6c6ef6a1…`; tests blob `884e0b9d… → 3094a782…`. Таким образом проверен слой двух файлов, не весь прежний 30-патчевый stack; другим файлам #0286 эта проверка ничего не утверждает. #0313 изменяет config summary/model selection, не эти два файла.

Проблема ограничена metadata: старый код сначала делал `display().to_string()`, затем превращал результат в Path, что меняло нативные байты имени. Определение каталога/overlay в `config_builder_target_path` получает уже неверный путь. Кандидат выбирает физический target на оригинальном Path; наружное текстовое отображение поля остаётся прежним. Сохранение и его правила не меняются.

Готовый штатный следующий фильтр: `app_server::config_builder::tests::config_builder_uses_the_original_profile_directory_for_target_metadata` (обычное и Unix non-UTF-8 имена; правильный overlay, writable, нет побочной записи). Ближайшие сценарии существующего caller: `app_server::http::tests::config::route_config_builder_returns_editable_module_slots` (HTTP DTO), `app_server::config_builder::tests::directory_save_has_explicit_precedence_over_late_fragments` (обычный directory save), `app_server::config_builder::tests::atomic_save_preserves_the_profile_symlink` (symlink на пути записи). Они не заменяют добавленный Unix regression. Не выполнены.

Контрольные суммы:
11ef9740523236a6336c5b4a21cec72bcf8072813bcb0a61a281da41e55b2057  candidate.patch
2b46e522098a2f4c6340c40e41d623d5429d033dc2bf965f42849502971f100c  predecessor-0286.patch
0d32982472632564741e30028f1d66f2740e18878efec4474c06b47fd04c2ae3  layering.log
