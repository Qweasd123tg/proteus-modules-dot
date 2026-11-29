# Modules: auth-тест на поставляемом воркере

Команды `auth openai_codex` уже принадлежат
`proteus-model-pack-module`, но проверка использовала
отдельный CLI в тестовом `proteus-reference-module`.
Убрана эта дублирующая ветка, а существующий тест запускает
поставляемый бинарник. Рабочая авторизация не меняется.

Тест проверяет статус с пустым и заполненным синтетическим
файлом, отсутствие тестовых токенов в stdout и stderr,
повторный logout и отказ на ошибочные команды. Реальных
аккаунтов и сетевого входа нет. Тестовый reference по-прежнему
работает как IPC-фикстура и отвечает на `--version`.

База Modules: `b476a8cca8f0906455753014622d8fbdc08e7899`.
Из корня Modules: `git apply --check modules-auth-test-production.patch`,
затем `git apply modules-auth-test-production.patch`.
Целевая команда: `cargo test --locked -p proteus-model-pack-module --test auth_commands`.

Прошёл тест CLI рабочего пакета и все 5 нативных проверок
`model_exports` на reference. Бинарник reference отклоняет
старую команду, не меняя указанный синтетический файл;
версия проверена, каталог из 20 рабочих модулей актуален.
