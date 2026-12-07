# PR19: не публиковать process package с непредставимым путём

Точная база Desktop `85bfbe765abe8c43f08b4ad76935e7a767fe5012`.
`src/catalog/install/component.rs` Git blob до
`6161278d9f389424bb48c5002f9e7b4ff0f0cff6`, после
`65f15eb6377f5d42538822a9a93384e642994374`.
Патч SHA-256 `56d84d72a6ae72587f25eae707358bc508ec80b3a179dab7ae91f4c407019420`.

Раньше полностью проверенный пакет переезжал в final UUID-папку, и только
потом полученный путь исполняемого файла обращался в UTF-8 для argv.
Если родительский managed root на Unix содержит имя не в UTF-8,
installer возвращал ошибку и не делал receipt, но новый пакет оставался.
Это достижимо: `HOME` и `PROTEUS_HOME` читаются как OS paths. Повторные
попытки создавали по новой папке. Из тех же root, id и executable строим
целевой argv до `install_checked`; ошибка та же, но больше ничего не
публикуется. Обычные и относительные пути преобразуются как прежде.
Не добавляем uninstall, уборку старых версий или новые требования к путям.

Регрессия использует настоящий `prepare` и filesystem publisher с инертным
пакетом. Плохой UTF-8 root заранее содержит постороннее artifact directory;
после ошибки он должен содержать только эту папку и те же bytes sentinel.
В существующей проверке успешной установки дополнительно сверяется
`argv[0]` с реальным установленным executable. Проверки корректной
контрольной суммы/старого бинарника и очистки при invalid checksum сохранены.

**Граница с lease:** предыдущий Core runtime witness переключает A→B,
выгружает idle A и снова запускает A из старого snapshot. Активные и когда-либо
допущенные файлы нельзя удалять по одному исчезнувшему receipt. Этот дефект
находится до любого Core request: `prepare` вернул Err, Desktop не имеет
Target/receipt, а сохранённые пути не трогаются. ProcessModule delete не
открывался в Desktop UI и не добавлен этим изменением.

Точный hunk проходит forward/reverse strict `git apply --check`, и
с опубликованной веткой wildcard templates его **component.rs**-часть
сходится в обоих порядках. Для isolated native proof подготовлены
неизменённый production stage, `Contents` и manifest helpers; только
неиспользуемые ZIP/GPUI части исключены. Используется прежний изолированный
переходник SHA-256 с системным OpenSSL и контрольным дайджестом, отсутствие
в кэше Rust sha2 не скрывается. Python runner проверяет frozen source and
cache digests, берёт общий native.lock, затем две маленькие direct Rust
сборки с 30-MiB budget. Никаких renderer/module binaries эта проверка
не запускает; это не полный Desktop, не точный парный Core DTO build.

## Нативный результат Linux

В обоих вариантах та же suite: 3 Desktop installer tests + один контроль
SHA-256. Прямой rustc 1.95.0 в отдельной папке, source receipt
`d0190e1e904985bccccfa011a8c8e3d823e19302f5d3e43b325a5b3827cc5e41`.
No Cargo, GUI, device/global config, hosted Core или запуск модуля.

- До: **3 прошли, 1 ожидаемо упал**. При уже возвращённой ошибке UTF-8
  `read_dir` зафиксировал две папки: `retained-package` и новую `demo-UUID`.
  ELF SHA `5c32c4f721975e6faa68dd669d43be580011dc405681fc20abbe738975cc44d5`,
  лог SHA `ed5d9b25076f6a997ce6a86ac6d60e0a2bd5005b4790b521001daad274ce0558`.
  ELF был одноразовым собственным артефактом; identity и лог сохранены.
- После: **4/4**, включая отсутствие новой папки и сохранение sentinel.
  Нормальная установка сохраняет прежний бинарник, выдаёт точный argv,
  bad checksum не публикуется. ELF 10,342,928 B, SHA
  `691087f3f0c44d4a6351a69f35140aed6d51461cfae4087e94e19e953b3de8a9`;
  лог SHA `a6c69fc8fd05a393a7589fe4ec5e199ae95f27a5624fb510ab32e85818fc8e4f`.
- Хеши входных архивов сверены. Общий build lock удержан только на короткий
  red/green. Максимальный наблюдённый расход рабочей файловой системы
  11,124,736 B, минимально свободно 2,484,785,152 B. Полная сборка Desktop
  и paired Core runtime не прогонялись.

Публичный before.native-log excerpt убирает абсолютный путь стенда; его хэш
отличается от хэша полного диагностического лога, указанного выше. Для
повтора в обычной сборке Desktop примените патч на точной базе и запустите
`cargo test --locked catalog::install::component::tests -- --test-threads=1`.
