# Core: прямая штатная проверка текстовой команды /usage

Upstream Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` +28 `273730ec056cbb893e81d3b2ea9732b76762a9ef`. Проверен комбинированный локальный патч `core-format-text-usage-from-borrowed-snapshot-with-witness.patch`, SHA-256 `919cdc04d54fbab7f608778478083b2c0739aa82cee56ee9a5fe4a6d1a4483ab`, содержащий изменение e0dcc011… и прямой тест 8fc933a2…. Точное результирующее дерево +29 `0253a0e0c58ff4ddd42e2d9011b74e8523ebc057`, строгие apply и reverse-check прошли, checkout равен индексу. Cargo.lock прежний (Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`).

| Штатная проверка | Итог |
|---|---:|
| `usage_command_renders_saved_exchange_without_running_a_model` | 1/1, 0,11 с |
| `usage_projection_keeps_last_tie_and_unknown_usage_without_resending_history` | 1/1, 0,00 с |
| `usage_latest_http_uses_the_existing_addressed_session_and_requires_both_model_parts` | 1/1, 0,09 с |

Первый тест вызывает обычный `execute_command(None, "/usage")`: без storage получает строку `null`; после записи одного синтетического обмена с именем «модель» и 7 выходными токенами получает прежний формат pretty JSON. Ревизия и хеш журнала не изменились. Активный провайдер отключён, реальная модель не запускалась. Этот тест проходит через обычный **Owned** snapshot; ветвь незавершённой публикации (**Borrowed**) остаётся доказана отдельным изолированным стендом автора, а не этим нативным прогоном. Две соседние проверки проверяют прежний выбор последнего использования и контракт HTTP-адресации.

Rust 1.95.0, `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run` реально пересобрал Core в прежнем target за 1м25с; 3/3 из нового ELF, отдельные HOME/XDG и проверенные локальные фикстуры. Не запускались полный suite, внешний сервер, реальные провайдеры или публикация.

Удалён только один старый неиспользуемый RED ELF с SHA `f4326b7…`: дважды проверены inode/один hardlink и отсутствие держателей. Освобождено **115 548 160 Б** (304 017 408 → 419 565 568 Б). Оба зелёных rollback ELF (+27 и исправленный +28), исходники, логи и хеши старого RED результата сохранены. Новый warm target сохранён.

Контрольные суммы:
fb036ad3b2d859a663f088dac38132f02a13944833fb5c68137e5aeba6bd20c3  trees.log
d69f5dd28b0400e5edb5a19860d25fb31be6d079ae526bea9d140d06cb41d47e  no-run.log
c6dbc117a3ff4f35bd644c6698584106635db302c8d11bf207a91ab85d9d0091  usage_command_renders_saved_exchange_without_running_a_model.log
84b07df4e1ff03cef6c7279897aef62bb69f44ac6510cc767f826b3b3fa83c5c  usage_projection_keeps_last_tie_and_unknown_usage_without_resending_history.log
03fd7074338a15bd3221f23639780e1a7cdb71742a26b0a258bc8584bd340bc1  usage_latest_http_uses_the_existing_addressed_session_and_requires_both_model_parts.log
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
66b3e61f5fb40523e64ab38b544c232316c1fed4dd56a29b39bd00ac28ee6173  cleanup.log
3d13186d3d548279473cb170f5e8f11b89ffec1b522aaee8fb8f774c765ab7e7  prior-evidence.sha256
65730badd9894c9ee6f38c3d9044b345f662186275eb669ba639e65a97181ff5  red-exe-preserved-provenance.sha256
b504c32e7d60e6680e94cd0275c93a3b99d0a09797bac56a509c1dcc9ac5eaa1  prior-exes-preserved.sha256
Новый ELF: e06d9e8a6d0da47a7a33d5c615ec1a4f6bc427fc05642ec59e65f3c5c7ee792d
