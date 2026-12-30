# A0028: Событийно освобождать закрытые детали инструмента

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/mod.rs:676 release_closed_tool_detail; session.rs:963`

## Причина
Per-frame maintenance scans queued/details maps for closed owners even when no closure state changed.

## Минимальная работа и архитектурный срез
Track closing owner IDs and cleanup precisely when animation/reveal complete; reopen or reset cancels pending release.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
on_close(id) -> closing.insert(id);
on_animation_end(id) if still_closed => release_detail(id);
on_reopen(id) => closing.remove(id);
```

## Инварианты, зона и эксперимент
Preserve existing authorization and reconciliation, view visit/reset, changing snapshots, late replies, reduced motion/final frame, eviction; many open tool details vs ordinary small. Count sweep visits and CPU; payoff conditional.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 80 retained opened details ×60fps×60s: ≥288 000 map entry inspections→0 idle steady-state, per-close transition work retained. Empty typical path no gain.
