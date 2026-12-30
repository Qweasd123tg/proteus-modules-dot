# Кандидат Desktop: владение ревизиями расширений и освобождение retired процессов (HOLD)

**Черновик, не номер DOT. Не вливать автоматически до нативной проверки.** Полная связная правка в отдельном patch-файле; приложение main, vendor/GPUI, редактор ввода, pins, shared Forge и контракты/IPC не изменены. База Desktop `8b32381fb8574bc27bc17dc9d0a85f717e201ea4`, корневой AGENTS прочитан. 44 файла, +856/−536 (включая тесты). SHA256 патча `43cb761f4349a060e0a03cc36ae861a1dcf801dd9dd7e663418053e2e073f21a`, Git blob `956e96255245e0a537dc68afcedb34b732f41a73`, patch-id `371380ac7f59550e43d0d4c92b42251de687c994`. Root выполнил строгий indexed apply/check/reverse на всех 44 точных исходных Git blobs с базы, сравнил все postimage blob с isolated candidate, diff --check чист.

## Причина
Загрузка каталога сохраняла `Vec<&'static Installed>` и создавала каждую новую ревизию через Box::leak. Даже если расширение/окна/процесс давно исчезли, память манифеста оставалась навсегда. Дополнительно старый runtime после rehost может удерживаться в нескольких Workspace.extension_processes, поэтому замена глобального каталога сама по себе не освобождает все старые владельцы.

## Решение
- **A/B:** заменить зависимость идентификаторов и имён языков от статического Installed на дешёвое владение Arc<str> / SharedString; типы JSON/значения прежние, serde rc уже включён, pinned SharedString использует shared allocation для длинных строк. Панели, бейджи, drag/order snapshots, settings, action targets и маршруты сохраняют ID даже после смены каталога. Показываемый пакет по-прежнему из одного согласованного снимка, без глубокого копирования Manifest. 
- **C2:** каталог хранит Arc<Installed>; неизменившаяся строка использует тот же Arc identity, новая ревизия получает новый Arc. Content routes/document/settings captures держат ровно свой Arc при необходимости. Runtime PackageBinding Current/Retired владеет Arc и сохраняет точную identity; слабое зеркало связывает реестр с runtime без циклов. Открытый старый view и отложенные действия не переходят самовольно на новую ревизию; права и safety guards остаются прежними.
- **C3:** регистрируются weak workspace + идентификатор реально удержанного процесса только после успешного retain, включая несколько окон при rehost. При retirement и последнем detach выполняется deferred weak runtime recheck (retired + пустые views). Из workspace удаляется только слот, который всё ещё указывает на entity ID старого runtime, никогда на нового преемника. Независимое живое окно/документ/parked panel всё ещё имеют законное право удерживать прошлую ревизию; это не мгновенное удаление. Исторические weak registry records по-прежнему чистятся при следующем runtime creation (без retained manifest). Изменения не должны затронуть активные процессы, настройки, callback identity и открытые поверхности.

## Что уже подтверждено
1. Actual Desktop `cargo check --offline --locked --no-default-features -p proteus-native --tests` на конечном C2+C3 **PASS, 1m26s**; лог SHA256 `1da5b6e8bc9971280a045ff10fd589b25a7d5ed86fd598c6005b93fc7aa97995`. Это компиляция реальных test targets, не запуск и не default jemalloc/native GPU. Отдельные A, B, C2 проходили свои проверки; промежуточные diagnostics исправлены.
2. Exact source-extracted native fixture Rust1.100.1 release: реальные старые/новые Manifest и Installed, точный reuse_installations старый Box::leak и новый Arc, фактический parser для легальных manifests, реальный pinned ExtensionMetadata, BadgePlace, advertised protocol constants. serde1.0.229 rc/derive, serde_json1.0.152 preserve_order, anyhow1.0.104. Только неиспользуемый accepts_session_update опущен; icon adapter panic если вызван (фикстуры не используют icon). Нет GPUI/процессов/реального rescan диска; system allocator, не production jemalloc. 7 чередующихся пар, отдельно stress и controls. Новая версия проверяет точную identity неизменившегося package и Weak expiry каждой предыдущей generation, удерживает её пока simulated active Arc, после последнего drop она исчезает.

| Fixture (Pss_Anon KiB медиана, после removal) | Старый | Новый |
|---|---:|---:|
| 100 изменённых ревизий с легальным `_meta` 64KiB, stress | 6908 | 472 |
| 100 неизменённых ревизий 64KiB | 468 | 348 |
| 100 изменённых ревизий без большого payload | 376 | 176 |
| одна 64KiB ревизия | 340 | 348 |

Stress current: 6904→472 KiB, после удаления −6436KiB (~6,285 МиБ), base136/136 KiB, VmHWM8148→1752KiB. Это синтетический стресс конкретного жизненного цикла, **не реальный обычный размер manifest/не RAM всего Desktop**, старый рост линейный по сохранённым поколениям. Обычные manifests могут быть значительно меньше, пересканирование не обязано происходить часто. Вторые 7 пар подтвердили те же retained Pss_Anon. Время/CPU сильно шумит из-за одновременной нативной компиляции, **нет подтверждённого ускорения или стабильной регрессии**. 
Fixture SHA256 bench.rs `d47022a36ff2728893ae3e699f4e31afc3c29fd08814049c8c8f7f9c98b67133`, old binary `788dbf035fcbdff835ec04a28af00e2d834c278bb0f37ff232e51e9541332bb4`, new `eca111bc0484c031d299fdd3594200489bef5b6ad50cb37ca7fe838c197650b9`, results.json `f52c26a206d6e1ab0e1c49314b14e68e312764c5fafbe77e6ef275fd9aea0be0`, cpu-results.json `d7c38890a105238b7a765efb91b55f93cd2782fd1541e65fc00c769e8db9a8aa`.

## Оставшийся gate
Нативная линковка bin proteus-native в процессе; запланированы тесты:
- repeated_legal_large_manifest_revisions_release_each_previous_generation
- unchanged_installation_keeps_identity_and_old_revision_lives_only_with_its_owner
- retired_idle_runtime_releases_all_rehost_slots_but_not_the_successor
- published_package_keeps_old_surfaces_and_dispatches_new_surfaces_separately (реальный Process + старый panel до last detach, новое поколение отдельно, слабые refs затем исчезают).

Далее релевантные settings/document/rehost/badge/panel/native exchange checks; сравнить поведение и lifetime с production default allocator. Scope: не push в main приложений; после всех нужных проверок перенести **точные** проверенные patch bytes в очередной numbered slot и отметить итог. Риск: большой связный diff, поэтому не засчитывать и не вливать до runtime-верификации; если потребуются исправления, пересчитать hash и перепроверить оба направления. 
