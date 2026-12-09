# Core: штатная проверка кандидата с буквальным идентификатором «-»

Опубликованный кандидат `coupling/candidates/core-distinguish-dash-module-from-unselected-slot.patch` в Dot `081d16e0dfdebf33b83fe14b793131df6859aee6`: Git blob `4878e3ce7282ae0b0dfda8a8d41b7f439567eead`, 4145 Б; SHA-256 `b23fbaf512febdd3acc9673eebfbf05d3b0bcb928198ce745a165879de7d622a`. Скачанный файл совпал побайтно с кандидатом автора. Core upstream `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, исходный +27 `73d6795dbd8ca60853521b96eed75144c2752f25`, выходной +28 `b297c00bbbace8a084d84cc2aa068ccfaad2f4a3`. Строгое применение и обратная проверка прошли; рабочее дерево совпало с индексом. Cargo.lock прежний (Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`).

Rust 1.95.0, `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run`: заново собран **Core** в существующем target за 1м28с; два точных фильтра из нового ELF прошли 2/2.

- Новый `literal_dash_keeps_its_provenance_and_is_offered_when_unselected`: реальный ID «-» показывается доступной альтернативой, пока слот не выбран, и с происхождением «process» после выбора.
- Существующий `map_does_not_list_configured_hooks_as_inactive_alternatives`: подключённые хуки не возвращаются в список неактивных альтернатив.

Оба теста пассивны: строят описание из данных, не запускают модули. Не запускались полный suite, GUI, сеть, провайдеры и публикация. Новый warm ELF остался в текущем target, прежний +27 ELF сохранён целиком в собственной папке на том же разделе и сверён по SHA-256. Этот проход ничего не удалял и не менял разрешений.

Контрольные суммы:
b23fbaf512febdd3acc9673eebfbf05d3b0bcb928198ce745a165879de7d622a  remote-candidate.patch
b82a64f717a99da7716b5bfac9b190e1651354e958e615e5ce68649a1b4d5d02  no-run.log
28f04331d9c08ca20b013fb7355c7c0fb2acc633b18a58265886f0a17cf5fd8a  literal_dash_keeps_its_provenance_and_is_offered_when_unselected.log
7f311885c3a75585f9c1bd694ed8346fb618a9cb5da9a8fbf672a752d80ee32a  map_does_not_list_configured_hooks_as_inactive_alternatives.log
7b821e63b6486541c00958735d61608bbcc9f524fe9388344fd083808d81c691  trees.log
Новый ELF: f4326b7fbeddfa809cca52d5553edbc2ddad803c5f7bbd332a4140d11bb16d0e
Сохранённый +27 ELF: c09690a1e2549f4b37dc9d4b9f10656fd37795f9830a90e6be777e5a03aa4e61
