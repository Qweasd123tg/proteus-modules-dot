# A0018: Поколение структуры вместо глобальной ревизии проекции

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/routes/session/messages/list.rs:164,1096–1129,1162`

## Причина
projected_at uses global store revision while a content-only patch doesn't advance it; next window movement repeats reduce→nest→project→pending→weights even if shape unchanged.

## Минимальная работа и архитектурный срез
Maintain certified structural generation, independent from text changes; reproject only on structural dependencies.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if projection.structure_rev == transcript.structure_rev && local_deps_match { reuse_projection(); } else { rebuild(); }
```

## Инварианты, зона и эксперимент
Preserve detach, row/queue/status/permissions/group toggles, anchors and unknown/replay broad fallback. Test continuous append +100 backward/forward moves, exact row/group order/anchors, complete projection count and CPU. Related A0008 but independent reproject trigger.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4097-part stable answer, 100 actual window moves after fine content flush: full projections 100→0 при certified structural/local unchanged; ≥409700 part visits + shape visits in those moves vanish. Mounting/visible updates remain; no moves no gain.
