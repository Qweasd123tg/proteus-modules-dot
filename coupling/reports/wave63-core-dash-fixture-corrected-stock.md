# #0289 после согласования штатного теста: весь пассивный рендер топологии

Опубликованный в Dot `af6de811f4f091b3d17cb3929bf6891a0a1efeeb` #0289 (Git blob `4878e3ce7282ae0b0dfda8a8d41b7f439567eead`) меняет представление только для действительного буквального ID «-». В `slot_order_tests.rs` существующий первый слот задан с `active_module: None` и действительной альтернативой `module("first", "-")`. Старое утверждение `!slots[0].contains("available:")` считало дефис значением отсутствия выбора; его отказ зафиксирован на исходном #0289. В `process_adapters/config.rs:217–219` допускаются непустые ID, а `domain/module_manifest.rs:86–89` явно оставляет идентификаторы модулей открытыми. Отсутствие выбора — `None`; его не надо выводить из строки. Фикстура по-прежнему требует отсутствие первого слота в Runtime path и сохраняет проверки порядка и лимита альтернатив.

Новый однострочный test-only diff заменяет только это утверждение на `slots[0].ends_with(" | available: -")`; продуктовые байты не меняются. Из отдельного временного Git index объединённый replacement реально реверсирован и применён обратно. Исходный Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, исходный +27 `73d6795dbd8ca60853521b96eed75144c2752f25`, опубликованный +28 `b297c00bbbace8a084d84cc2aa068ccfaad2f4a3`, исправленная форма +28 `273730ec056cbb893e81d3b2ea9732b76762a9ef`. Lock не изменён (Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`).

**10/10 всего штатного `core::topology_render::`**, включая прежде красный тест порядка/лимита, буквальный дефис и provenance, хуки, обрезку узлов, Markdown, Mermaid, различение отсутствия модуля и невыбранного слота. Rust 1.95.0, `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run` реально пересобрал Core в том же target за 1м30с. Затем весь scope исполнен из нового ELF; 862 теста вне scope не запускались. GUI, сетевой провайдер, публикация и полный suite не проверялись. Исходники в рабочей копии совпали с индексом; резервные два ELF сохранены побайтно, ни одного файла в этом прогоне не удаляли.

Контрольные суммы кандидатов и результатов:
e53271dd8c735d6b2339490fe1fed4ad7c9a64a73ed52a40c2c45047a8aedf87  core-align-slot-order-test-with-literal-dash.patch
23e616db785dacbeb77f84e6ed22bf22eb78db4a0cf71d4700940455f914f6ca  core-distinguish-dash-module-from-unselected-slot.patch
31fdda873bf64be5ad87a9f81365787930d54b590d06e2015ccb1061ba2d4e8a  trees.log
7b1eee3509942dcd16bf70b81b3e41c8a6b3b57af62ec74cf1f29ea24ee7b3f3  changed-paths.log
4038e6089372b7576d3011489481611c73c22521de89c69cfe4eaed22097856d  no-run.log
6cb6e758bffa67eaac6ff9d925c198a538e1bd82061eed5052893045d7e5a931  test-list.log
5f1693b204bc80d5943e692b03e920825c8617d60ab8d6a35797d1377352f6fd  topology-scope.log
241d017a78fb1b7ff2fccc776807ed5fe16fc79c6663c5bd0551f1eed75cbcd4  prior-exes-preserved.sha256
Новый ELF: 227b4e56b35e9653320bcbaecdbabb2ba49f022581fe88b158212326420f86d6
