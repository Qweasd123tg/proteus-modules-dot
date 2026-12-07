# Повторить на своём Linux

Начните с чистой временной копии Core. Ветку с рабочей установкой и каталог её сессий не используйте. Примените серию в указанном порядке до дерева `573cf1e05d3fc9ddf9a57bf0e6ff0df7d6608ef0`. Не подменяйте порядок и не отключайте ограничения запуска.

Два теста без внешнего Workflow используют штатные Python-фикстуры по путям в полном дереве исходников Core. Для запуска из подготовленного workspace:

```sh
cargo test -p proteus-core --lib core::runtime::tests::execution::admitted_unary::admitted_direct_unary_uses_configured_v14_model_without_chat -- --exact
cargo test -p proteus-core --lib core::runtime::tests::execution::process_tool_disconnect_after_effect_is_not_a_pre_dispatch_failure -- --exact
```

Для третьего теста соберите независимо пример `context-inspect-worker` из этой папки и штатный `proteus-context-pack-module` из совместимых исходников Modules. Проверьте ревизии и SHA обоих ELF. На Linux должен работать штатный restricted Bubblewrap с пользовательским и сетевым пространствами имён. Запуск с этим же профилем, без обхода ограничений:

```sh
PROTEUS_TEST_CONTEXT_INSPECT_WORKFLOW_BIN=/absolute/path/context-inspect-worker \
PROTEUS_TEST_CONTEXT_PACK_BIN=/absolute/path/proteus-context-pack-module \
cargo test -p proteus-core --lib core::runtime::tests::external_context_inspect::external_workflow_observes_selected_context_and_empty_control -- --ignored --exact
```

Ожидается один пройденный тест на команду, а не `running 0 tests`. Последний тест сам сравнивает два профиля. На лабораторном стенде его не запускали: предварительная проверка стандартного restricted-режима с безвредным процессом остановилась на `NETLINK_ROUTE: Operation not permitted`. Режим не ослабляли. Это инструкции для будущего штатного запуска Cargo; лабораторный отчёт не доказывает штатную сборку Cargo или Portable.
