# A0041: Одна Git-операция для совпадающих параллельных запросов

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb; Core read-only 608f6239a780e3513274c7107cdde42fe3d991dd  
**Пути:** `Files packages/files/src/git.rs::poll; Git main.rs::refresh; Core HTTP workspace/git/status.rs changes_summary/changes_paths/changes`

## Причина
Files paths and Git details/summary can independently invoke porcelain v2 status when visible together. Semantics differ (paths skips branch).

## Минимальная работа и архитектурный срез
Coalesce only concurrent compatible authorization/worktree/generation read intents; derive exact per-consumer projection/caps from one observation, detailed branch/stats only when required.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let observation = concurrent_reads.coalesce(key, requested_need);
project_exact(observation, request_kind);
```

## Инварианты, зона и эксперимент
Core outside zone: approval before any edits. No TTL/freshness guesses or combining different authorization. Exact branch/cap/truncation/pathspec/HEAD/rebase/rename/errors/generation controls; if different scanning semantics cannot match use old path. Measure real overlapping requests, spawn/read/CPU.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 overlapping compatible paths+full status pairs:200→100 git status processes (−50%). With summary third compatible caller 300→100; separate non-overlapping no gain; preserve read semantics.
