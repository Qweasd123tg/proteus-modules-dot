# P5, P6 и P7: четыре патча в одной сборке

Core `058bf7ffea5f9e2a661028f47318dd9da84c7d3b` с [P5: пропуск уведомления без подписки](../../p5-open-points/pr12-skip-unsubscribed-turn-settled/0001-skip-unsubscribed-turn-settled.patch), [P7: вывод task_id](../../p7-coordination/pr16-task-id-owner/0001-own-resumable-label-in-task.patch) и двумя патчами P6: [общее FIFO](../../p6-long-resources/pr14-local-stream-fifo/0001-extract-local-stream-fifo.patch) → [отдельный тип итога](../../p6-long-resources/pr14-local-stream-fifo/0002-type-stream-terminal.patch).

Проверены два варианта порядка: P5 → P7 → P6-1 → P6-2, и P6-1 → P6-2 → P7 → P5. Сам P6-2 требует P6-1. В обоих вариантах общий diff побайтно одинаков, SHA-256 `5e28abf041cd5dbebba300fba8e4582f38c258d6f2c138145c62be9353b4a67a`. Обратное применение вернуло чистую копию.

**8/8 точечных нативных тестов на одном Core:** три P5 (подписчики, область уведомления, завершение после таймаута хука), два P6 (типизированный итог и освобождение курсора), три P7 (вывод ID, метаданные и частичный результат). Проверка журнала P5 использует реальный отдельный JSONL-воркер из [зафиксированной пары Modules](../p5-p6-p8-2026-12-08/provenance.json).

Rust/Cargo 1.95.0, `cargo test --locked -j 2 -p proteus-core --lib <фильтр> -- --exact`, `CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0`. Сборка 1 мин 35 с. Тестовый ELF 114 720 688 байт, SHA-256 `365620a524094ee3981813b93cb727fb150039d32b91bc96050026386b7ab578`. [Точные имена тестов](result.json). Это проверка, что патчи можно взять вместе, не полный тестовый набор и не приёмка пяти волн. [Что ещё нужно для закрытия](../../acceptance/P5-P9.md).
