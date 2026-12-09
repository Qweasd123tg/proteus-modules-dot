# #0275: числовой курсор за концом истории без восстановления

Проверен опубликованный replacement на Dot `6553cfba69f75ac38959f003eb4caa6fbcabf541` (Git blob `3e93c2d794b15cca9492947c9a4a2c187c676769`, 7436 Б). Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` +25 патчей: `3ee46c7dea4176c2cc494342d0e3165409fa3b73`, обратный `git apply --index --check` для replacement прошёл. Неизменный Cargo.lock: Git `f838a4ce2a2b5044ec95d17f51b105d93b604f19`.

В `route_history_can_read_requested_cold_session_without_changing_live_registry` временно добавлена одна проверка на существующем локальном хранилище: один сохранённый ряд, действительная именованная ревизия, числовой `before=2`. Тот же реальный обработчик `history_page_json` выдал `history position is outside the requested revision` в двух режимах:

| Состояние индекса | Обращения к журналу |
|---|---:|
| Проверенный индекс цел | **0** |
| Через существующий CacheFaults имитировано отсутствие индекса | **4** |

Считаются запросы открытия снапшота и чтения записей, не байты, время I/O или cache requests. Режим с отсутствующим индексом показывает, что счётчик действительно фиксирует путь восстановления. Никакого изменения продуктового кода или попытки запустить старый бинарник для A/B.

Rust 1.95.0, `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run`: пересобран только Core за 1м27с; отдельный тест из нового ELF прошёл 1/1 за 0,14с с локальными фикстурами, сверенными по SHA-256. Использован обработчик в процессе теста, не внешний HTTP, реальный провайдер или полный suite. При выходе исходник побайтно восстановлен, рабочее дерево идентично индексу, исходный тёплый ELF восстановлен и сверён. Ничего не опубликовано.

Контрольные суммы:
d6c867fca650238b3ac3824617a50bbf629b50d69f40cbc6df191305adf906cd  temporary-assertion.diff
d29e8861ed13d1f8119f91d3f81a91b61768e194d6f8808048f49edf433fbb85  no-run.log
e379e688ac0a1adbfdf0cfa78187bd300969c675775a03655e508133b3fc3f73  stock-regression.log
5bbf8da35d6dff8f8cc624a9ef9e884e05ba937036d1b229298474ed66bad228  restored.log
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
ELF с временной проверкой: 640aef1dfe7f893c39140b60ba0fbcae1191ebe34367d39253c0e5db4d5d31f9
