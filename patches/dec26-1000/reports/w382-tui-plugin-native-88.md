# W382: восстановленный нативный TUI / plugin runtime

30 декабря 2026, отдельный cloud-стенд. TUI base `54df77824138052a7e426c74bdc9114b2049848a`, AGENTS проверен. Не новый production patch, не полный продукт. Снимок TUI содержит выбранные точные изменения `client.rs` (#1147 только client, #1191, #1232, #1234) и `panel.rs` (#1235), но plugin crate исходный на base. Локальные Rust 1.100.1 (20ddd0171)/Cargo 1.100.1 (3acc79c0c), установленный штатным скриптом OpenTUI v0.9.15 host static lib и Debian headers/PC из официальных пакетов; Cargo.lock, пины, host packages и приложения не изменялись.

Команда `CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 cargo test --offline --locked -p opencode-plugin --lib` с корректными OPENTUI_LIB_DIR, PKG_CONFIG_SYSROOT_DIR/LIBDIR и LIBRARY_PATH. Нативная сборка 15m21s, unit tests 9.78s.

```
Finished test profile [unoptimized] target(s) in 15m 21s
test result: ok. 88 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 9.78s
```

Проверки уровня plugin runtime: reconciliation, ownership/content handles, lifecycle, limit/permission/approval, provider/worker cancellation and mailbox. Это не интеграционная проверка #1235 panel и не полная TUI/GUI сборка. Следующий шаг — TUI all integration binary, узкие plugin limits/surface/diffs, с test-only #1235 fixture. Без измерения whole-app RAM/CPU.