# P4 / PR11k: запуск выбранного HTTP-сеанса без старого пути

## Что сейчас реально существует

- Публичный запуск: `main.rs:214` → `app_server/http.rs:73 run_http_app_server`. До выбора цели он **требует** путь конфигурации или явный resume, затем `config.modules.session_storage.is_some()`. После запуска он **требует** `server.session_dir_path()`; текущий выбранный SQLite-порт не владеет таким старым `SessionStore`.
- `app_server/startup.rs:32 launch_http_selected` — всё ещё только старый HTTP. Явные `--resume-session` и fresh ведутся строгим маршрутом `launch_selected`. При допустимом Desktop preferred путь сперва создаётся обычная служба хранилища; ошибку preferred ловит ветка `launch_or_resume_latest_with_storage`. Подменить preferred на новый locator означает либо открыть старый движок, либо молча открыть другой чат.
- `app_server.rs:515 LaunchSession::MigratedText`, `launch_migrated_text_fixture`, `core/runtime/migrated_text_session.rs` конструкторы и специальный HTTP scope доступны только тестам. Положительный TCP в PR11j указывает на реального выбранного писателя, но его обвязка находится в `app_server/http/tests/migrated_text_sqlite.rs`; это **не** production-адаптер и не подтверждение запуска продукта.
- `ModuleCatalog::selected_session_storage` не изобретает legacy-провайдера, если слот отсутствует; но сам публичный HTTP требует слот, прежде чем доберётся до выбора. Оставить в профиле старый слот как запасной вариант нельзя.
- `AgentRuntimeBuilder::build` уже перед `PreparedAssembly` проверяет выбранный режим, полную подпись эффективного профиля и canonical seed через типизированный порт; выбранная ветка `launch_inner` уже использует только оперативный event sink и не вызывает legacy `session_selection::restore`. Их переиспользовать и не строить второй рантайм.

## Минимальный следующий стык (без нового публичного формата)

Вызов авторизованного Rust-контроллера создаёт закрытое значение `VerifiedHttpStartup`; пользовательский URL, env, CLI path и данные журнала его не создают. Владелец startup различает **две** несовместимые цели до любых эффектов:

```text
Legacy { strict_resume | fresh | preferred_or_latest }   // прежние правила как есть
VerifiedSelected(VerifiedHttpStartup)                    // ровно один уже выбранный сеанс
```

Для выбранного запуска нужны четыре независимо проверенные части:

1. Независимый ожидаемый `MigratedTextProfile`: каноническая рабочая папка, SHA эффективного `AppConfig`, `SessionId`, точные модель, reasoning/stream и permission. Не решать актуальные значения по сохранённому `TurnOpened`. Прежний `modules.session_storage`, инструменты, хуки, пользовательские override, attachments и другие пока неподдерживаемые пути отвергаются.
2. `MigratedTextBirth` и владение портом: `scope,log_id,generation,session_id,base_seal_sha256,canonical_seed_sha256,boundary` + позитивное доказательство выключенного старого писателя/уникальной активированной цели. Одно владение реальным `Arc<dyn MigratedTextSeedStore>` только из проверяющего контроллера. Сначала read-only проверка, затем повтор head под тем же захваченным lease; release при ошибке без изменения режима. Никаких mock или схожего файлового пути.
3. Авторизованная `ScopedHttpState`: точный bind loopback/token/origin и единственный адрес/alias из уже проверенной цели. Отдельно от `HttpAppState::new_for_workspace` с каталогом и legacy locator — не выдавать выбранный режим через него, пока транспортная команда не закроет `/resume`, `/new-session`, каталог, fallback, настройки и другие торчащие маршруты. Этот стык не требует трогать ABI, Desktop или формат `ready`.
4. Собранный `ModuleCatalog` из того же неизменного профиля. Нельзя принимать подменённую сборку с тем же текстовым именем. Проверка raw CLI `fresh/resume/preferred` — до загрузчика п. 1, эти поля у выбранной цели вообще отсутствуют; противоречивый вход ошибочен. Не передавать общий «optional storage» как второй кандидат.

`launch_http_selected` сначала выбирает **тип цели**. Только ветка Legacy может вызвать `selected_storage`, `PreparedSession::from_dir`, `launch_or_resume_latest` и ветку preferred fallback. Selected после preflight передаёт ровно один проверенный план штатному `launch_inner` и на любой ошибке возвращает её без fallback. Не вызывать listener.bind / stdout ready / publish catalog до получения подготовленного scoped-state и проверенного live bound seed. Существующий default/обычный preferred не меняется.

## Что здесь готово и что проверить

Этот документ проектирует узкую предварительную проверку до сборки. В этом пакете она не добавлена в штатный запуск: для него сначала нужны реальный порт выбранного хранилища и отдельное состояние HTTP. Подготовленный тестовый кандидат не включён в эту серию.

Следующий позитивный критерий: реальное выбранное API/CLI с проверенными marker, stamp, профилем и SQLite-lease; отсутствие старого actor/donor mounts; ordinary send/read на real loopback после readiness. Негативные до запуска: смешанные intent, mismatched workspace/profile/destination hash, отсутствующий/старый marker, stale head, BUSY, unconfirmed. Для каждого — точный класс отказа, 0 запусков старого/нового actor при readonly-отказе, нет HTTP readiness, DB/journal контрольные суммы неизменны, не открыть новый или latest чат. Отдельная контрольная ветка: обычный Desktop preferred fallback всё так же работает только в Legacy. Позитив/негатив на искусственной истории, не пользовательских сессиях.
