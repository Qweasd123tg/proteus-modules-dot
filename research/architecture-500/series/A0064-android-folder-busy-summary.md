# A0064: Счётчик статуса папки вместо обхода её участников в кадре

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/session_catalog.rs:127–140 folder_busy; ui/session_list.rs:47–50`

## Причина
Each visible collapsed folder checks members/hits every frame to show busy.

## Минимальная работа и архитектурный срез
Update per-group busy count as part of exact catalog/search layout generation and watch status changes; render reads count.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let busy = folder_summary[layout_revision][group].busy_count != 0;
```

## Инварианты, зона и эксперимент
Filtered group counts only matching running sessions, unfiltered other; preserve order/duplicate/first-known watch and layout/identity auth. 1/100/4096 cards, animating folder, status/context changes; p95 and catalog refresh cost. Scope Android only.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4096 idle matching closed-folder cards×60fps×1s:245 760 member tests→60 constant-summary reads, plus4096 pass per catalog/search generation. First-running short-circuit typical smaller; count4/8B per group.
