# A0057: Топология вкладок отдельно от временной геометрии перетаскивания

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/tabs/mod.rs:42 tab_layout; src/ui/tabs/view.rs:18 render_tabs; src/ui/tabs/split.rs:108 resize_split`

## Причина
Render and drag build/filter display snapshot and clone layout to compute one split ratio; persistent write already only finish.

## Минимальная работа и архитектурный срез
Keep one topology for immutable availability revision, overlay transient drag sizes on geometry calculation; commit final via current update_tabs.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let display = cache.get_or_rebuild(layout_rev, availability_gen);
let geometry = display.rects(size, active_split_override);
```

## Инварианты, зона и эксперимент
App-only. No extra deep owner/store duplication. Preserve focus/selection/activity/available target, unavailable docs mid-drag, close/reopen/cross-pane, sidebar width distinct calculations, final persistence. 4/8 panes and20/500 tabs 120Hz, input/layout p95 and scratch; small controls.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 120 drag events+120 renders with stable500 tabs:240→1 clone/filter topology passes (120k→500 visits cold, warm0 extra). Rect/actual geometry and final persistence unchanged.
