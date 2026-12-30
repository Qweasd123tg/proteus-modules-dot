# A0073: Не читать latest_tool_state, когда полнота последнего Plan уже доказана

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/plan/src/{main.rs Plan::render,cache.rs Cache::read_mounted/input_key/entries_fingerprint,model.rs accepted_plan_update}`

## Причина
Relevant input triggers deferred latest_tool_state even if latest accepted tool appears in mounted entries. Tail presence alone cannot certify completeness.

## Минимальная работа и архитектурный срез
Require authoritative session/generation/latest accepted tool ID or absence certificate; use candidate only on exact identity, otherwise current HTTP.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
match coverage.exact_candidate(entries) { Some(tool)=>project(tool), None=>deferred_latest_tool_state() }
```

## Инварианты, зона и эксперимент
Core/IPC/contract owner approval. Preserve active vs last run, drafts/accepted args/older archive/409 readiness, failed concurrent updates, session/user-turn visibility/stale generation/errors/retry. 50k/125k history inside/outside tail, exact badges/popup and request count/latency. Related sparse entries not same mechanism.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 relevant Plan invalidations, assume80 authoritative exact head/absence certs:100 potential fresh deferred GET→20 (−80%). If tail insufficient100→100. Certificate needs Core authority approval, no invented response bytes.
