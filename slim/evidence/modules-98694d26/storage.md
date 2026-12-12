# Storage: совместимость с Modules 98694d26

- Modules: `98694d265acb8fba1d9aae6200d79ee579c802d7` (до обновления `b8f6191a004db2362daf55e840bc3f1b96382952`).
- Core SDK по Cargo.toml и Cargo.lock Modules: `ccaec5b94d8e0e6a827024f5962f368a079e9a5b`.
- Dot: `8369ffd09f53619350624576a909a2635f2cf654`. Проверка исходников, без компиляции и без заявлений о нативном паритете на новом SDK.

**Порядок:** применить 15 отмеченных файлов из `slim/ready/` сверху вниз, пропустив 0095, затем обязательно `slim/fixups/jsonl-empty-chat-recency.patch`. При применении всей серии Modules этот порядок относится к её Storage-части.

| Патч | Отдельно | По порядку |
|---|---|---|
| `0006-storage-journal-envelope.patch` | да | да |
| `0008-storage-terminal-envelope.patch` | да | да |
| `0012-storage-display-projection.patch` | да | да |
| `0019-storage-catalog-match.patch` | да | да |
| `0025-storage-derived-file-publish.patch` | да | да |
| `0029-storage-bounded-reader.patch` | да | да |
| `0035-storage-context-replay.patch` | да | да |
| `0044-storage-sqlite-boundary-digest.patch` | да | да |
| `0050-storage-single-execution-projection.patch` | да | да |
| `0066-storage-sqlite-execution-page.patch` | да | да |
| `0072-storage-sealed-stage.patch` | да | да |
| `0079-storage-page-cursor.patch` | да | да |
| `0085-storage-stream-candidate-rows.patch` | да | да |
| `0092-storage-control-owner-validation.patch` | да | да |
| `0095-storage-image-path-traversal.patch` | конфликт | конфликт; пропустить |
| `0104-storage-display-message-parts.patch` | да | да |

**0095 заменён в upstream для этой базы.** Исторический патч остаётся для b8f6191a. Коммит `38f2aca80a9b5d33776e9c1ffec336bf2543df38` объединил проверку, смену владельца и удержание вложений через `attachments::visit_messages` и `visit_messages_mut`, включая `HookTrace`. Старый обход не покрывает эти записи; `conversation_migration.rs:15` и `objects.rs:1` конфликтуют. Не применять частично, в том числе отдельный фрагмент rollback. Два небольших отличия 0095 не перенесены: общий предикат нижнего регистра 64-символьного image ID и более узкий callback по ID и пути. Это не основание заменять новый обход.

**Зависимости.** Для исправления времени пустого чата проверены четыре варианта: без патчей и с одним 0019 не применяется, с 0025 и с 0019+0025 применяется. Опциональный `slim/fixups/0050-unused-uuid-import.patch` только после 0050: без 0050 в исходнике ещё два обращения к Uuid. Опциональное объединение тестов `slim/optional/test-build-w09/storage-replies.patch` проверено отдельно от основного набора.

**Контроль.** Проверены `git apply --check --whitespace=error-all`, применение и откат в чистых копиях с побайтовой проверкой. 15 ready в обратном порядке с исправлением recency в конце дали те же файлы. Два пути (сначала обновление Modules, затем 15 ready + recency; сначала те же патчи на старой базе, затем полный diff обновления Modules) тоже совпали. Только 0025, 0029 и 0092 пересеклись с изменёнными файлами в принятом наборе: `service.rs`, `object_io.rs`, `service/control.rs`. Новая логика staging, retention, `load_persisted` и обход HookTrace сохранены. Одинаковые исходники не заменяют тесты исполнения.
