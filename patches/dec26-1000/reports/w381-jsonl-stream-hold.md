# W381: отрицательный результат — потоковая запись локального журнала TUI

Не нумерованный production patch. TUI base `54df77824138052a7e426c74bdc9114b2049848a`, только локальная история ввода/stash (не canonical SessionStore). Пути `packages/cli-rs/crates/local/src/jsonc.rs` и `jsonl.rs`; входные blobs после DOT #1055 и #1054/#1060/#1068/#1093/#1150: 215224a4bb3e7a298aa80d6c358ee4f7f06699d5, 66b52496f60f5044f77bb66c1aad26bb0947bf6b. Изолированный кандидат SHA256 a54dcb27ae5a7f9b56599153cf67c267be93c8971f090180e01f575a334dd2a3.

Гипотеза: temp-file rewrite через BufWriter и общий JSONC writer вместо полной serialized String на запись. Append одной записи, lock, flush/sync/rename и проверка конкурирующего писателя не менялись. 46 значений с Rust 1.100.1 -O и фактическим serde_json 1.0.157: точные compact/pretty bytes, Unicode, числа JS, short writes и raw ENOSPC при четырёх смещениях на значение. Параллельная сборка зависимостей делала стенд шумным. `write_synced` (10 записей по 4MiB, /tmp, wall ns, A/B/A):
```
112302522 399955631 159171594
76781329 132156789 70975823
63463799 133478947 108084676
78492798 165486047 88436221
73011385 206685864 105874722
142029031 181404357 104720642
138171506 139447496 94968061
```
B медленнее обеих A во всех семи парах; 1MiB escaping и 90B обычные записи смешаны. Не публиковать candidate как production: нет выигрыша в скорости, память не замерена, `holds` перед repair всё еще сериализует запись. Возможный следующий шаг — потоковое сравнение в holds без изменения записи и error behavior, с независимым CPU/память/целый repair A/B после завершения сборки. Статус HOLD.

Другой кандидат: Markdown `render.rs::ProseText::Fragment` повторяет source при длинном editable tail. SDK `ViewRoute.content` уже держит Arc<Content>, но при новой ревизии сохранённый Arc может продлить жизнь всего старого source/context. Desktop фактически отправляет languages/contributors и тему из 12 полей. Нужен real mounted-content A/B с rich tail, code-heavy/edits/held и проверкой переходного peak. Изменения не сделаны.

Desktop remote follow `src/ui/chat/mobile/projection.rs` создает до 100 owned сообщений; улучшение транспорта/State требует согласования с владельцем IPC, не изменено.