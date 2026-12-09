# Core: опубликованный #0305 и шесть дополнительных проверок чтения

Dot `14d7a78cc7f4d9e902a34a17bcde56a18d64f261`, `coupling/ready/0305-core-format-text-usage-from-borrowed-snapshot-with-witness.patch`. Raw Git blob `19589dcce300d0b06364b58f7f01922d30dd087c`, 4377 Б (UTF-8), SHA-256 `919cdc04d54fbab7f608778478083b2c0739aa82cee56ee9a5fe4a6d1a4483ab`. Побайтно совпал с проверенным кандидатом Wave65; строгий обратный apply-check прошёл. Upstream Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` +29: индекс и checkout `0253a0e0c58ff4ddd42e2d9011b74e8523ebc057`; Cargo.lock Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`.

| Дополнительный штатный сценарий | Результат |
|---|---:|
| Последняя холодная страница использует display source и повторно проверяет его перед отдачей | 1/1, 0,19 с |
| Обновление готового транскрипта читает display records, не канонические записи | 1/1, 0,15 с |
| Холодная страница не удерживает массив всего архива | 1/1, 0,26 с |
| Восстановление на пустой, короткой и ровно заполненной странице | 1/1, 1,77 с |
| Новая ревизия не подставляется вместо утраченной старой | 1/1, 0,30 с |
| Кэш телеметрии не делает устаревшими историю и активность вызывающей стороны | 1/1, 0,00 с |

Все шесть проверок новые относительно предыдущего отчёта о Core+29; прямой /usage и два теста /usage/latest не повторялись. Использован существующий ELF `e06d9e8a6d0da47a7a33d5c615ec1a4f6bc427fc05642ec59e65f3c5c7ee792d`; синтетические локальные данные, раздельные HOME/XDG, сверенные фикстуры. Нет пересборки, провайдеров, активных инструментов, полного suite, удаления или исходниковых изменений. Эти сценарии дополняют проверку чтения, не доказывают Borrowed ветвь штатного /usage.

Контрольные суммы:
919cdc04d54fbab7f608778478083b2c0739aa82cee56ee9a5fe4a6d1a4483ab  published-0305.patch
a9b7ff69c6f5ebebc2d93abb4dfd55ed919aba3de21a115331993144aceaf30e  cold_latest_page_uses_the_display_source_and_checks_it_again_before_returning.log
94d06577581d05b12de7ce2d9b3ca677dcab7261b10f586fce2d2383d7bc10d6  cold_page_does_not_keep_the_archives_row_allocation.log
9239a9ed95635a1cb18e82640fde525c0fe5275eb55b60da805cfadd7f7a652f  completed_transcript_refresh_uses_display_records.log
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
6b7f910c63723e82f7ae0604ebc97b4e4b6650dfcc4dac7616c4782b6ea45693  history_recovery_covers_empty_short_and_exact_page_boundaries.log
084c36aaf25d010b39d9950482c78073535da4126d4d6952f72a7b8885852765  history_recovery_never_relabels_new_source_as_a_lost_revision.log
d768195f33c1178fd27cb9bb7be80dd50bf195a7f7b57b1ae5a0ada49188648a  status.log
cec3a78048972b9a18eb3864476e2ad9d802d36255d39f0460f3cc66c5212487  telemetry_cache_reuses_ready_state_but_keeps_caller_history_and_activity_current.log
