# PR11p: только первое чтение выбранной сессии из Desktop

База Core: точное дерево PR11o, `proteus-pr11o-http-scope…/tree`; Desktop:
зафиксированная копия `96a2f0cd43d85a1d9b368acd0992e7ebd1861cac`. Код Desktop не менялся.

## Что реально нужно первому открытию

- `Desktop src/ui/workspace/startup.rs::restore_core` сперва вызывает
  `Api::resume(dir)` для сохранённых нужных вкладок. Если ничего не
  возобновилось и разрешён fallback, вызывает `Api::bootstrap()` → один
  `Api::resume(bootstrap.session_dir)`. **Успешный** bootstrap с `null`
  запускает `/sessions` и `/new-session`. Это не допустимый ответ
  выбранного режима.
- `Desktop src/api/mod.rs::{bootstrap,resume}`: обычные DTO
  `AppBootstrap{session_dir,cwd}` и `StdioOutput::Response` с
  `SessionOpened{session_dir,workspace_path,activity}`. Не менять ABI.
  Вариант `resume_with_preview` уже умеет при 404/405 от
  `/resume/stream` попробовать необязательный cached-tail и затем обычный
  `/resume`. Для этого прохода обе дополнительные проекции закрыты.
- После этой пары Desktop поднимает поток событий и отдельно может
  запрашивать конфигурацию/каталог. Поэтому этот критерий не означает, что
  вся штатная GUI готова. В частности, холодный Fresh обычно требует
  `/new-session` и не относится к этому пути.

## Точный допуск и ответ (только выбранный scoped listener)

Хост решает готовность до bind/ready: готовый `SelectedHttpReady` от
выбранной ветки, подтверждённое начало проекции, ровно одна immutable
alias, аутентифицированный loopback и прежний Origin gate. Самый узкий
следующий допуск — включаемая внутренним хостом возможность attach
(по умолчанию выключена даже в текущем PR11o listener). Не вводить
авторизацию через path/query/options.

| Запрос | Допустимое действие и форма | Отказ |
|---|---|---|
| `GET /bootstrap` | Взять alias только от готового scoped owner, взять тот же settled gate, вернуть `Some(alias)` и точный workspace. Не смотреть каталог/старую БД. | Pending/unknown/shutdown ⇒ 409, не выдавать alias и не отвечать 200/null. Запрос не выбирает сеанс. |
| `POST /resume` с нынешним `ResumeSessionRequest` | Точное сырое равенство alias до любой нормализации, тот же settled gate, вернуть `SessionOpened` именно о существующем handle. Обернуть через нынешний `command_response` и вернуть id. | Чужая/неполная цель ⇒ обычный negative command response, без открытия/замены. Pending/unknown ⇒ структурированный отказ, не принимать прежний префикс как новый подтверждённый. Плохой JSON ⇒ нынешний 400. |

Обе реализации читают единственную выбранную сессию, не публикуют
активность, не подписываются на глобальный канал и не вызывают `start_session`,
legacy `resume_session`, `AppConfig::load`, `PreparedSession::from_dir`
или `remember_server`. Вторая операция называется resume на wire ради
совместимости, но здесь лишь идемпотентное чтение идентичности уже
работавшего scoped handle.

## Статус исходника и следующий точный тест

Добавлен самостоятельный `http/selected_desktop_attach.rs`, который
использует существующий `MigratedTextFixture::settled_server` без новых
типов запроса и без изменений shared usage/router/state. **Он ещё не
подключён, поверхность не расширена, новый native тест не запускался.**
При общей интеграции нужны только внутреннее явное включение, immutable
alias getter для bootstrap (не брать alias из URI) и два точных
dispatch-case в selected allowlist/handler. Старые stock handlers не
переделывать. Не добавлять SSE, list, stream, alias enumeration или
other-session fallback в этот цикл.

Проверка на проходе после подключения: на существующем стенде с закрытой
копией настоящего текста, известным bootstrap alias и контрольной
квитанцией, нативный Rust-клиент или внешний TCP-клиент использует ровно
DTO-пару текущего Desktop. Проверить повтор того же POST, тот же alias,
workspace/id, отсутствие запуска второго процесса, отсутствие создания
новой сессии и изменений физической SQLite/sidecars по правилам
независимого наблюдателя, прежние host/origin/token ограничения.
Неприменимый bootstrap query не меняет alias; другой или path-equivalent,
но не побайтно равный alias не проходит. Неподключённые routes остаются
404, обычный legacy startup остаётся побайтно прежним. Не запускать GUI и
не выдавать этот результат за полноценное Desktop-подключение.
