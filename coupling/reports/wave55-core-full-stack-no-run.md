# Core: штатный тестовый бинарник полного стека после #0259

**Сборка без запуска тестов прошла.** Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, Dot `ebe4908b1dccfba962b6554b47e0ee3c9559ef65`. Исходное дерево из 1 079 Git-записей `0de6d898279f6699b67db599c2fe49f5099446b2`. В новом временном дереве в строгом порядке применены все **22 ожидающих Core-патча**; 22 Git blob и размер сверены с точным Dot. Итоговое дерево `b08f74148e53292c70558a1289fac26ec64968fa`, включая #0245 → #0259. `Cargo.lock` неизменен, Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`. У исходников нет незанесённых изменений после компиляции.

```sh
cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run \
  app_server::http::tests::session_reads::route_context_can_read_requested_cold_session_without_changing_live_registry
```

Rust 1.95.0 по штатному `rust-toolchain.toml`, новый пустой `CARGO_TARGET_DIR`, копия существующих архивов, без непроверенных версий и без подмешивания прежнего тестового ELF. Отладочная информация отключена переменными профиля, инкремент отключён, фичи штатные. Cargo завершился с кодом 0 за **2м53с**, пять предупреждений, без ошибки. Фильтр имени не уменьшает объём компиляции lib test; он записан для точной идентификации цели.

`nm` нашёл точный символ `proteus_core::app_server::http::tests::session_reads::route_context_can_read_requested_cold_session_without_changing_live_registry` в новом ELF, не запуская его. Бинарник сохранён локально, SHA-256 `ef82f7787f35f20e45a239f8269dcbb754220bcb2daaadcfd8b2c778d6353e4b`; промежуточные файлы моего одноразового target и дублирующая копия кэша удалены.

**Не заявляю проход теста на этих 22 патчах.** Предыдущий 1/1 относился к узкой серии #0245+#0259 и готовым фикстурам. Здесь не выполнялся ни один тест, не подставлялись исполняемые модули, не запускались Core provider, сеть, установка, сборка Portable или CI. Источники и удалённые ветки не менялись.

Контрольные суммы: `stock-no-run.log 4c3f11efa29983dcd0f24fddf9779b44867105ab4a6eee52fcfa40b8cf6c67f6`; `stack.tsv 2eff311a02173bf8c42f179774f41ea85cc706a99377ad803dc9d302495ce4eb`; `named-symbol.log 6f8ce739b6eb6eb8e6670e1fd30cb5259a64217a2d26df23332dcad7b05c61b9`.

