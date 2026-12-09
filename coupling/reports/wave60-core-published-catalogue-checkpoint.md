# Опубликованный #0283: сверка байтов и дополнительные штатные проверки

Dot `74564469427da5040c12c0545170962b8e2b7e70`, `coupling/ready/0283-core-dont-rederive-known-resident-catalogue-preview.patch`. Считанный Git blob `7182675daf0febbb45358c11350ccdf2e86f1119`, 2686 Б, SHA-256 `7ea0f69217a1bc86574dae8cc1f70bcaa4fdffe5f5f2a6322ccd6ca48c6604c0`; побайтно совпадает с протестированным Wave59 экземпляром. `git apply --index --reverse --check --whitespace=error` прошёл. Core upstream `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` +26, индекс и рабочее дерево `adbebf051b0caba2979a7181cc035ee0e3bc9d70`; неизменный Cargo.lock Git `f838a4ce2a2b5044ec95d17f51b105d93b604f19`.

Зависимость от #0220 содержательная: он вводит `CompletedTranscript::paged_catalog_preview` и старый потребитель, который заменяет #0283. #0275 в исполняемом стеке именно исправленный один раз. Не проверено применение #0283 в одиночку к исходному upstream.

| Дополнительный штатный тест | Результат |
|---|---:|
| `only_complete_paged_projections_retain_the_catalog_preview`: превью только у подтверждённой неполной страницы | 1/1, 0,00 с |
| `http_resume_exposes_preview_while_strict_history_is_blocked`: временное представление до строгого чтения, затем переход к проверенному | 1/1, 0,10 с |
| `stored_summary_updates_notify_the_http_stream`: обновление и переподключение потока каталога | 1/1, 0,06 с |
| `prepared_view_never_mixes_an_older_summary_with_a_newer_transcript`: сводка и страницы не смешивают ревизии | 1/1, 0,05 с |

4/4 новых по отношению к Wave59; прежние 2/2 не повторялись. Использовался ранее собранный ELF `221c4ae15d11d5eb6b4cf32a50999d20e29065dfdcac47018d4e421f0ecc7d7c` и проверенные локальные фикстуры. Новая компиляция, внешний сервер/провайдер, полный suite, замеры и изменения checkout/target не выполнялись. Эти проходы проверяют границы метаданных и проекции, не измеряют число сканирований в изменённом helper.

Контрольные суммы:
7ea0f69217a1bc86574dae8cc1f70bcaa4fdffe5f5f2a6322ccd6ca48c6604c0  published-0283.patch
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
b37cfa95d36c9a70ff091d4513a58ff3fc3833c7f3512e5d36bbc840d34726e7  http_resume_exposes_preview_while_strict_history_is_blocked.log
13638f39c55832ce7e7ba097e0348d83257ed8a88854076dd320e7b349515d53  only_complete_paged_projections_retain_the_catalog_preview.log
3639864d86b6cb31af977231cfe793056b3c47044c6669e38423617f7cd7081a  prepared_view_never_mixes_an_older_summary_with_a_newer_transcript.log
2508882b25a9a94bf56e13d617f23e9b11bdeb7690360fd87d9f7ec24b9d4fc2  stored_summary_updates_notify_the_http_stream.log
