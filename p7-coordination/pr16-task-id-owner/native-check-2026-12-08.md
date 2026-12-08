# P7 / PR16: нативная проверка переноса правила task_id

8 декабря 2026 проверил [опубликованный патч](0001-own-resumable-label-in-task.patch) на Core `058bf7ffea5f9e2a661028f47318dd9da84c7d3b` (базовое дерево `8b368eaf93f840744e3a3bc524c5cd3decacd1a1`). Патч применился без адаптации: оба исходных blob совпали с зафиксированными в README. В проверочную копию добавлен только этот патч. Cargo.lock не менялся (SHA-256 `0a4df2544fdb35df5da2fd822dbaf1bbceb6a648d175de97f01be3813d2b1175`).

Официальный Rust 1.95.0, Cargo 1.95.0, x86_64 Linux, два задания Cargo, профиль test без отладочных символов и инкрементальной компиляции. Четыре архива инструментов сверены с SHA-256 из официального манифеста. `rustfmt --check` и `git diff --check` прошли.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo test --locked -j 2 -p proteus-core --lib core::agent_control::task::tests::task_id_is_published_only_for_explicitly_resumable_results -- --exact
```

Сборка тестового Core: 3 мин 10 с. Целевой тест прошёл: **1/1**. В этом же нативном тестовом бинарнике отдельно прошли ещё **2/2**: `task_result_preserves_exact_child_session_and_existing_metadata` и `non_completed_task_outcomes_keep_status_partial_summary_and_workspace_visible`. Каждый фильтр выполнил ровно один тест. Бинарник: 114 476 064 байта, SHA-256 `7c4e79f8f7ebabb4cd3d464c145b069e351a2d41c04c773298b498b60e6534ef`.

Это проверка вывода идентификатора и метаданных на полном нативном тестовом Core с правкой. Git-изоляцию отдельным процессом, восстановление помощника после перезапуска, 852 остальных теста и полную приёмку P7 не запускал.
